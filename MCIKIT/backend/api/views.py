from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated
from rest_framework.response import Response

from backend.add_event.models import Event, EventRating, UserAnswer

from .exceptions import Conflict
from .pagination import StandardResultsSetPagination
from .permissions import (
    IsEventOrganizer,
    IsProUser,
    IsReviewOwnerOrEventOrganizer,
)
from .serializers import (
    EventSerializer,
    RegistrationSerializer,
    ReviewSerializer,
    UserBriefSerializer,
)

User = get_user_model()


def _event_datetime(event):
    return timezone.make_aware(
        datetime.combine(event.event_date, event.event_time),
        timezone.get_current_timezone(),
    )


def _parse_date(value, parameter):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError({parameter: "Expected an ISO date in YYYY-MM-DD format."}) from exc


def _parse_bool(value, parameter):
    normalized = value.lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    raise ValidationError({parameter: "Expected a boolean value (true/false)."})


def _registration_location(request, event, user):
    return request.build_absolute_uri(
        reverse(
            "api:event-registration-detail",
            kwargs={"event_id": event.pk, "user_id": user.pk},
        )
    )


def _register_user(event, target):
    """Add ``target`` to the event exactly once.

    Returns ``True`` when the registration was created and ``False`` when the
    user was already registered. The row lock keeps concurrent requests from
    exceeding ``max_members`` and makes the repeated PUT idempotent.
    """

    with transaction.atomic():
        locked_event = Event.objects.select_for_update().get(pk=event.pk)
        if locked_event.users_members.filter(pk=target.pk).exists():
            return False
        if locked_event.registration_closed:
            raise Conflict("Registration for this event is closed.")
        if not locked_event.has_free_slots():
            raise Conflict("The event has no free slots.")
        locked_event.users_members.add(target)
        return True


class EventListCreateView(generics.ListCreateAPIView):
    serializer_class = EventSerializer
    pagination_class = StandardResultsSetPagination

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsProUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        queryset = Event.objects.prefetch_related(
            "organizers",
            "extra_info__choices_list",
        )
        params = self.request.query_params

        search = params.get("search")
        if search:
            queryset = queryset.filter(
                Q(title_event__icontains=search)
                | Q(description_Event__icontains=search)
                | Q(event_place__icontains=search)
            )

        place = params.get("place")
        if place:
            queryset = queryset.filter(event_place__icontains=place)

        date_from = params.get("date_from")
        if date_from:
            queryset = queryset.filter(event_date__gte=_parse_date(date_from, "date_from"))

        date_to = params.get("date_to")
        if date_to:
            queryset = queryset.filter(event_date__lte=_parse_date(date_to, "date_to"))

        registration_closed = params.get("registration_closed")
        if registration_closed is not None:
            queryset = queryset.filter(
                registration_closed=_parse_bool(registration_closed, "registration_closed")
            )

        organizer = params.get("organizer")
        if organizer:
            try:
                organizer_id = int(organizer)
            except ValueError as exc:
                raise ValidationError({"organizer": "Expected an integer user id."}) from exc
            queryset = queryset.filter(organizers__id=organizer_id)

        ordering = params.get("ordering", "-date")
        ordering_fields = {
            "date": ("event_date", "event_time"),
            "-date": ("-event_date", "-event_time"),
            "title": ("title_event",),
            "-title": ("-title_event",),
        }
        if ordering not in ordering_fields:
            raise ValidationError({"ordering": ("Allowed values: date, -date, title, -title.")})
        return queryset.order_by(*ordering_fields[ordering])


class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Event.objects.prefetch_related("organizers", "extra_info__choices_list")
    serializer_class = EventSerializer

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsEventOrganizer()]


class EventReviewListCreateView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer
    pagination_class = StandardResultsSetPagination

    def get_permissions(self):
        return [IsAuthenticated()]

    def get_event(self):
        return get_object_or_404(Event, pk=self.kwargs["event_id"])

    def get_queryset(self):
        return self.get_event().ratings.select_related("user").order_by("-timestamp")

    def perform_create(self, serializer):
        event = self.get_event()
        if _event_datetime(event) > timezone.now():
            raise ValidationError({"event": "Future events cannot be reviewed."})
        if EventRating.objects.filter(user=self.request.user, event=event).exists():
            raise Conflict("A review for this event already exists.")
        try:
            serializer.save(user=self.request.user, event=event)
        except IntegrityError as exc:
            raise Conflict("A review for this event already exists.") from exc


class ReviewDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = EventRating.objects.select_related("user", "event")
    serializer_class = ReviewSerializer

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [IsAuthenticated()]
        return [IsAuthenticated(), IsReviewOwnerOrEventOrganizer()]


class EventRegistrationListCreateView(generics.ListCreateAPIView):
    serializer_class = RegistrationSerializer
    pagination_class = StandardResultsSetPagination

    def get_permissions(self):
        return [IsAuthenticated()]

    def get_event(self):
        return get_object_or_404(Event, pk=self.kwargs["event_id"])

    def get_queryset(self):
        return self.get_event().users_members.order_by("id")

    def list(self, request, *args, **kwargs):
        event = self.get_event()
        if not event.is_user_organizer(request.user):
            raise PermissionDenied("Only event organizers may view the participant list.")
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        event = self.get_event()

        if event.extra_info.exists():
            raise ValidationError(
                {
                    "answers": (
                        "This event requires answers to additional questions. "
                        "Use the web registration form."
                    )
                }
            )
        if event.users_members.filter(pk=request.user.pk).exists():
            raise Conflict("The current user is already registered for this event.")
        if not _register_user(event, request.user):
            raise Conflict("The current user is already registered for this event.")

        return Response(
            {"user": UserBriefSerializer(request.user).data},
            status=status.HTTP_201_CREATED,
            headers={"Location": _registration_location(request, event, request.user)},
        )


class EventRegistrationDetailView(generics.GenericAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [IsAuthenticated]

    def get_event(self):
        return get_object_or_404(Event, pk=self.kwargs["event_id"])

    def get_target(self):
        return get_object_or_404(User, pk=self.kwargs["user_id"])

    def put(self, request, *args, **kwargs):
        """Idempotently register ``user_id`` for the event."""

        event = self.get_event()
        target = self.get_target()

        if target != request.user:
            raise PermissionDenied("Users may only register themselves.")
        already_registered = event.users_members.filter(pk=target.pk).exists()
        if not already_registered and event.extra_info.exists():
            raise ValidationError(
                {
                    "answers": (
                        "This event requires answers to additional questions. "
                        "Use the web registration form."
                    )
                }
            )

        created = _register_user(event, target)
        return Response(
            {"user": UserBriefSerializer(target).data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            headers={"Location": _registration_location(request, event, target)},
        )

    def delete(self, request, *args, **kwargs):
        event = self.get_event()
        target = self.get_target()

        if target != request.user and not event.is_user_organizer(request.user):
            raise PermissionDenied(
                "Only the participant or an event organizer may cancel a registration."
            )
        if not event.users_members.filter(pk=target.pk).exists():
            raise NotFound("Registration was not found.")

        with transaction.atomic():
            event.users_members.remove(target)
            UserAnswer.objects.filter(user=target, extra_info__event=event).delete()
            team_answers = UserAnswer.objects.filter(
                extra_info__event=event,
                extra_info__field_type="team",
                team_members=target,
            )
            for answer in team_answers:
                answer.team_members.remove(target)

        return Response(status=status.HTTP_204_NO_CONTENT)


class UserListView(generics.ListAPIView):
    serializer_class = UserBriefSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = User.objects.filter(is_active=True).order_by("username")
        params = self.request.query_params

        search = params.get("search")
        if search:
            queryset = queryset.filter(
                Q(Name_User__icontains=search)
                | Q(username__icontains=search)
                | Q(Number_of_group__icontains=search)
            )

        role = params.get("role")
        if role:
            allowed_roles = {choice[0] for choice in User.USER_ROLES}
            if role not in allowed_roles:
                raise ValidationError(
                    {"role": f"Allowed values: {', '.join(sorted(allowed_roles))}."}
                )
            queryset = queryset.filter(role=role)

        return queryset


class UserDetailView(generics.RetrieveAPIView):
    queryset = User.objects.filter(is_active=True)
    serializer_class = UserBriefSerializer
    permission_classes = [IsAuthenticated]

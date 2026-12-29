from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from backend.api.pagination import StandardResultsSetPagination
from backend.api.permissions import IsProUser

from .models import ApplicationStatus, Notification, ParticipationApplication, WebhookEndpoint
from .reports import build_application_report, export_application_report_csv
from .serializers import (
    ApplicationApproveSerializer,
    ApplicationCreateSerializer,
    ApplicationRejectSerializer,
    ApplicationSerializer,
    NotificationSerializer,
    WebhookEndpointSerializer,
)
from .services import (
    approve_application,
    can_view_application,
    cancel_application,
    reject_application,
    submit_application,
    visible_applications_q,
)
from .webhooks import generate_secret


class CSVExportContentNegotiation(DefaultContentNegotiation):
    """CSV-эндпоинт отвечает файлом независимо от заголовка ``Accept``."""

    media_type = "text/csv"

    def select_renderer(self, request, renderers, format_suffix=None):
        renderer = renderers[0] if renderers else None
        return renderer, self.media_type


def _parse_bool_param(value, field):
    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "yes"}:
        return True
    if normalized in {"0", "false", "no"}:
        return False
    raise ValidationError({field: "Expected a boolean value (true/false)."})


def _application_queryset():
    return ParticipationApplication.objects.select_related(
        "event", "applicant", "assignee", "reviewer"
    ).prefetch_related(
        "history__actor",
        "event__organizers",
        "event__extra_info",
    )


def _application_location(request, application):
    return request.build_absolute_uri(
        reverse("workflow_api:application-detail", kwargs={"pk": application.pk})
    )


class ApplicationListCreateView(generics.ListCreateAPIView):
    serializer_class = ApplicationSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        queryset = _application_queryset().filter(visible_applications_q(user)).distinct()

        params = self.request.query_params
        scope = params.get("scope", "all")
        allowed_scopes = {"all", "my", "incoming", "assigned"}
        if scope not in allowed_scopes:
            raise ValidationError({"scope": "Allowed values: all, my, incoming, assigned."})
        if scope == "my":
            queryset = queryset.filter(applicant=user)
        elif scope == "assigned":
            queryset = queryset.filter(assignee=user)
        elif scope == "incoming" and not user.is_super_user():
            queryset = queryset.filter(event__event_organizer_records__user=user)

        raw_event = params.get("event")
        if raw_event not in (None, ""):
            try:
                event_id = int(raw_event)
            except (TypeError, ValueError) as exc:
                raise ValidationError({"event": "Expected a positive integer event id."}) from exc
            if event_id < 1:
                raise ValidationError({"event": "Expected a positive integer event id."})
            queryset = queryset.filter(event_id=event_id)

        status_value = params.get("status")
        if status_value not in (None, ""):
            if status_value not in set(ApplicationStatus.values):
                raise ValidationError(
                    {"status": ("Allowed values: " + ", ".join(ApplicationStatus.values) + ".")}
                )
            queryset = queryset.filter(status=status_value)

        return queryset.order_by("-created_at", "-id")

    def create(self, request, *args, **kwargs):
        serializer = ApplicationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = submit_application(
            request.user,
            serializer.validated_data["event"],
            serializer.validated_data.get("motivation", ""),
        )
        output = ApplicationSerializer(application, context={"request": request})
        return Response(
            output.data,
            status=status.HTTP_201_CREATED,
            headers={"Location": _application_location(request, application)},
        )


class ApplicationDetailView(generics.RetrieveAPIView):
    serializer_class = ApplicationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return _application_queryset()

    def get_object(self):
        application = super().get_object()
        if not can_view_application(self.request.user, application):
            raise PermissionDenied("You do not have access to this application.")
        return application


class ApplicationApproveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = ApplicationApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = approve_application(
            pk,
            request.user,
            serializer.validated_data["assignee"],
            serializer.validated_data.get("comment", ""),
        )
        return Response(ApplicationSerializer(application).data)


class ApplicationRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = ApplicationRejectSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = reject_application(
            pk,
            request.user,
            serializer.validated_data["comment"],
        )
        return Response(ApplicationSerializer(application).data)


class ApplicationCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        application = cancel_application(pk, request.user)
        return Response(ApplicationSerializer(application).data)


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Notification.objects.filter(user=self.request.user).select_related("application")
        unread = self.request.query_params.get("unread")
        if unread not in (None, "") and _parse_bool_param(unread, "unread"):
            queryset = queryset.filter(is_read=False)
        return queryset.order_by("-created_at", "-id")


class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(Notification, pk=pk, user=request.user)
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=("is_read", "read_at"))
        return Response(NotificationSerializer(notification).data)


class NotificationReadAllView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({"updated": updated})


class ApplicationReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        report = build_application_report(request.user, request.query_params)
        return Response(report)


class ApplicationReportExportView(APIView):
    permission_classes = [IsAuthenticated]
    content_negotiation_class = CSVExportContentNegotiation

    def get(self, request):
        content = export_application_report_csv(request.user, request.query_params)
        response = HttpResponse(content, content_type="text/csv; charset=utf-8")
        filename = f"applications_report_{timezone.localdate().isoformat()}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class WebhookListCreateView(generics.ListCreateAPIView):
    serializer_class = WebhookEndpointSerializer
    pagination_class = StandardResultsSetPagination
    permission_classes = [IsAuthenticated, IsProUser]

    def get_queryset(self):
        return WebhookEndpoint.objects.filter(owner=self.request.user).order_by(
            "-created_at", "-id"
        )

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user, secret=generate_secret())

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = {
            "Location": request.build_absolute_uri(
                reverse("workflow_api:webhook-detail", kwargs={"pk": serializer.instance.pk})
            )
        }
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )


class WebhookDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = WebhookEndpointSerializer
    permission_classes = [IsAuthenticated, IsProUser]

    def get_queryset(self):
        return WebhookEndpoint.objects.filter(owner=self.request.user)

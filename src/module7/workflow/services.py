"""Бизнес-правила заявок на участие.

Сервисный слой — единственный источник истины для переходов статусов, прав,
уведомлений и webhook-событий. API-представления только разбирают HTTP-запрос
и вызывают функции этого модуля.
"""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from backend.add_event.models import Event
from backend.api.exceptions import Conflict

from .models import (
    ACTIVE_STATUSES,
    ApplicationHistory,
    ApplicationStatus,
    Notification,
    ParticipationApplication,
)
from .webhooks import WEBHOOK_EVENTS, dispatch_webhook_event

User = get_user_model()

ASSIGNEE_ROLES = ("pro_user", "super_user")
MAX_TEXT_LENGTH = 2000


def _user_brief(user):
    if user is None:
        return None
    return {
        "id": user.pk,
        "username": user.username,
        "name": user.Name_User,
        "group": user.Number_of_group,
        "role": user.role,
    }


def _iso(value):
    return timezone.localtime(value).isoformat() if value else None


def application_webhook_data(application):
    """JSON-совместимое представление заявки для webhook-события."""

    return {
        "id": application.pk,
        "event": {
            "id": application.event_id,
            "title": application.event.title_event,
        },
        "applicant": _user_brief(application.applicant),
        "status": application.status,
        "motivation": application.motivation,
        "assignee": _user_brief(application.assignee),
        "reviewer": _user_brief(application.reviewer),
        "decision_comment": application.decision_comment,
        "created_at": _iso(application.created_at),
        "updated_at": _iso(application.updated_at),
        "decided_at": _iso(application.decided_at),
    }


def can_review_event(user, event):
    return bool(
        user and user.is_authenticated and (user.is_super_user() or event.is_user_organizer(user))
    )


def can_view_application(user, application):
    if not (user and user.is_authenticated):
        return False
    if user.is_super_user():
        return True
    if application.applicant_id == user.pk or application.assignee_id == user.pk:
        return True
    if application.event.is_user_organizer(user):
        return True
    # Организатор мог быть назначен через обратную связь EventOrganizer.
    return application.event.event_organizer_records.filter(user=user).exists()


def visible_applications_q(user):
    """Q-фильтр заявок, доступных пользователю по умолчанию."""

    if user.is_super_user():
        return Q()
    return Q(applicant=user) | Q(assignee=user) | Q(event__event_organizer_records__user=user)


def _validate_text(value, field, *, required=False):
    value = "" if value is None else str(value).strip()
    if required and not value:
        raise ValidationError({field: "This field is required."})
    if len(value) > MAX_TEXT_LENGTH:
        raise ValidationError(
            {field: f"Ensure this field has no more than {MAX_TEXT_LENGTH} characters."}
        )
    return value


def _notify(*, user_id, kind, title, message, application):
    return Notification.objects.create(
        user_id=user_id,
        kind=kind,
        title=title,
        message=message,
        application=application,
    )


def _event_organizer_ids(event):
    return set(event.event_organizer_records.values_list("user_id", flat=True))


def submit_application(user, event, motivation=""):
    """Создать заявку ``user`` на ``event`` в статусе ``pending``."""

    if not (user and user.is_authenticated):
        raise PermissionDenied("Authentication is required.")
    if event is None:
        raise ValidationError({"event": "This field is required."})
    motivation = _validate_text(motivation, "motivation")

    with transaction.atomic():
        try:
            locked_event = Event.objects.select_for_update().get(pk=event.pk)
        except Event.DoesNotExist as exc:
            raise ValidationError({"event": "Event was not found."}) from exc

        if locked_event.registration_closed:
            raise Conflict("Registration for this event is closed.")
        if locked_event.extra_info.exists():
            raise ValidationError(
                {
                    "event": (
                        "This event requires answers to additional questions. "
                        "Use the web registration form."
                    )
                }
            )
        if locked_event.users_members.filter(pk=user.pk).exists():
            raise Conflict("The current user is already registered for this event.")
        if ParticipationApplication.objects.filter(
            event=locked_event,
            applicant=user,
            status__in=ACTIVE_STATUSES,
        ).exists():
            raise Conflict("An active application for this event already exists.")
        if not locked_event.has_free_slots():
            raise Conflict("The event has no free slots.")

        try:
            with transaction.atomic():
                application = ParticipationApplication.objects.create(
                    event=locked_event,
                    applicant=user,
                    status=ApplicationStatus.PENDING,
                    motivation=motivation,
                )
        except IntegrityError as exc:
            raise Conflict("An active application for this event already exists.") from exc

        ApplicationHistory.objects.create(
            application=application,
            actor=user,
            action=ApplicationHistory.Action.CREATED,
            from_status="",
            to_status=ApplicationStatus.PENDING,
            comment="",
        )

        organizer_ids = _event_organizer_ids(locked_event)
        organizer_ids.discard(user.pk)
        for organizer_id in sorted(organizer_ids):
            _notify(
                user_id=organizer_id,
                kind=Notification.Kind.APPLICATION_CREATED,
                title="Новая заявка на мероприятие",
                message=(
                    f"Пользователь {user.Name_User} подал заявку на мероприятие "
                    f"«{locked_event.title_event}»."
                ),
                application=application,
            )

        application.event = locked_event
        application.applicant = user
        dispatch_webhook_event(
            WEBHOOK_EVENTS[0],
            application_webhook_data(application),
        )
        return application


def _get_locked_application(application_id):
    try:
        application = (
            ParticipationApplication.objects.select_for_update()
            .select_related("event", "applicant", "assignee", "reviewer")
            .get(pk=application_id)
        )
    except ParticipationApplication.DoesNotExist as exc:
        raise NotFound("Application was not found.") from exc
    return application


def _lock_event_for_application(application):
    event = Event.objects.select_for_update().get(pk=application.event_id)
    application.event = event
    return event


def approve_application(application_id, actor, assignee_id, comment=""):
    """Одобрить ожидающую заявку и назначить исполнителя."""

    if not (actor and actor.is_authenticated):
        raise PermissionDenied("Authentication is required.")
    comment = _validate_text(comment, "comment")

    with transaction.atomic():
        application = _get_locked_application(application_id)
        event = _lock_event_for_application(application)

        if not can_review_event(actor, event):
            raise PermissionDenied(
                "Only an event organizer or super_user may approve applications."
            )
        if application.status != ApplicationStatus.PENDING:
            raise Conflict("Only pending applications can be approved.")

        if assignee_id is None or assignee_id == "":
            raise ValidationError({"assignee": "This field is required."})
        try:
            assignee_pk = int(assignee_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError({"assignee": "Expected an integer user id."}) from exc
        assignee = User.objects.filter(
            pk=assignee_pk,
            is_active=True,
            role__in=ASSIGNEE_ROLES,
        ).first()
        if assignee is None:
            raise ValidationError(
                {"assignee": "Assignee must be an active pro_user or super_user."}
            )
        if assignee.pk == application.applicant_id:
            raise ValidationError({"assignee": "Assignee must differ from the applicant."})

        if event.registration_closed:
            raise Conflict("Registration for this event is closed.")
        already_member = event.users_members.filter(pk=application.applicant_id).exists()
        if not already_member and not event.has_free_slots():
            raise Conflict("The event has no free slots.")

        now = timezone.now()
        application.status = ApplicationStatus.APPROVED
        application.assignee = assignee
        application.reviewer = actor
        application.decision_comment = comment
        application.decided_at = now
        application.save(
            update_fields=(
                "status",
                "assignee",
                "reviewer",
                "decision_comment",
                "decided_at",
                "updated_at",
            )
        )
        if not already_member:
            event.users_members.add(application.applicant)

        ApplicationHistory.objects.create(
            application=application,
            actor=actor,
            action=ApplicationHistory.Action.APPROVED,
            from_status=ApplicationStatus.PENDING,
            to_status=ApplicationStatus.APPROVED,
            comment=comment,
        )

        applicant_message = (
            f"Заявка на мероприятие «{event.title_event}» одобрена. "
            f"Исполнитель: {assignee.Name_User}."
        )
        if comment:
            applicant_message += f" Комментарий: {comment}"
        _notify(
            user_id=application.applicant_id,
            kind=Notification.Kind.STATUS_CHANGED,
            title="Заявка одобрена",
            message=applicant_message,
            application=application,
        )
        if assignee.pk != application.applicant_id:
            _notify(
                user_id=assignee.pk,
                kind=Notification.Kind.ASSIGNED,
                title="Вам назначена заявка",
                message=(
                    f"Вы назначены исполнителем по заявке на мероприятие "
                    f"«{event.title_event}» (заявитель: {application.applicant.Name_User})."
                ),
                application=application,
            )

        application.assignee = assignee
        application.reviewer = actor
        dispatch_webhook_event(
            WEBHOOK_EVENTS[1],
            application_webhook_data(application),
        )
        return application


def reject_application(application_id, actor, comment):
    """Отклонить ожидающую заявку с обязательной причиной."""

    if not (actor and actor.is_authenticated):
        raise PermissionDenied("Authentication is required.")
    comment = _validate_text(comment, "comment", required=True)

    with transaction.atomic():
        application = _get_locked_application(application_id)
        event = _lock_event_for_application(application)

        if not can_review_event(actor, event):
            raise PermissionDenied("Only an event organizer or super_user may reject applications.")
        if application.status != ApplicationStatus.PENDING:
            raise Conflict("Only pending applications can be rejected.")

        application.status = ApplicationStatus.REJECTED
        application.reviewer = actor
        application.decision_comment = comment
        application.decided_at = timezone.now()
        application.save(
            update_fields=(
                "status",
                "reviewer",
                "decision_comment",
                "decided_at",
                "updated_at",
            )
        )

        ApplicationHistory.objects.create(
            application=application,
            actor=actor,
            action=ApplicationHistory.Action.REJECTED,
            from_status=ApplicationStatus.PENDING,
            to_status=ApplicationStatus.REJECTED,
            comment=comment,
        )
        _notify(
            user_id=application.applicant_id,
            kind=Notification.Kind.STATUS_CHANGED,
            title="Заявка отклонена",
            message=(
                f"Заявка на мероприятие «{event.title_event}» отклонена. " f"Причина: {comment}"
            ),
            application=application,
        )
        application.reviewer = actor
        dispatch_webhook_event(
            WEBHOOK_EVENTS[2],
            application_webhook_data(application),
        )
        return application


def cancel_application(application_id, actor):
    """Отозвать ожидающую заявку заявителем."""

    if not (actor and actor.is_authenticated):
        raise PermissionDenied("Authentication is required.")

    with transaction.atomic():
        application = _get_locked_application(application_id)
        event = _lock_event_for_application(application)

        if application.applicant_id != actor.pk:
            raise PermissionDenied("Only the applicant may cancel the application.")
        if application.status != ApplicationStatus.PENDING:
            raise Conflict("Only pending applications can be cancelled.")

        application.status = ApplicationStatus.CANCELLED
        application.decided_at = timezone.now()
        application.save(update_fields=("status", "decided_at", "updated_at"))

        ApplicationHistory.objects.create(
            application=application,
            actor=actor,
            action=ApplicationHistory.Action.CANCELLED,
            from_status=ApplicationStatus.PENDING,
            to_status=ApplicationStatus.CANCELLED,
            comment="",
        )

        organizer_ids = _event_organizer_ids(event)
        organizer_ids.discard(actor.pk)
        for organizer_id in sorted(organizer_ids):
            _notify(
                user_id=organizer_id,
                kind=Notification.Kind.STATUS_CHANGED,
                title="Заявка отозвана",
                message=(
                    f"Пользователь {application.applicant.Name_User} отозвал заявку "
                    f"на мероприятие «{event.title_event}»."
                ),
                application=application,
            )

        application.applicant = actor
        dispatch_webhook_event(
            WEBHOOK_EVENTS[3],
            application_webhook_data(application),
        )
        return application

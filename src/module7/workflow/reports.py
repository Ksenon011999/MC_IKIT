"""Отчёт по заявкам за период и экспорт в CSV."""

import csv
import io
from datetime import date

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import ApplicationStatus, ParticipationApplication


def _parse_date(value, field):
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise ValidationError({field: "Expected an ISO date in YYYY-MM-DD format."}) from exc


def _require_report_access(user):
    if not (user and user.is_authenticated):
        raise PermissionDenied("Authentication is required.")
    if not user.is_pro_user():
        raise PermissionDenied("Only pro_user or super_user may view reports.")


def _filtered_applications(user, params):
    _require_report_access(user)

    today = timezone.localdate()
    default_from = today.replace(day=1)
    raw_from = params.get("date_from")
    raw_to = params.get("date_to")
    date_from = _parse_date(raw_from, "date_from") if raw_from else default_from
    date_to = _parse_date(raw_to, "date_to") if raw_to else today
    if date_from > date_to:
        raise ValidationError({"date_to": "date_to must be on or after date_from."})

    raw_event = (params.get("event") or "").strip()
    event_id = None
    if raw_event:
        try:
            event_id = int(raw_event)
        except (TypeError, ValueError) as exc:
            raise ValidationError({"event": "Expected an integer event id."}) from exc
        if event_id < 1:
            raise ValidationError({"event": "Expected a positive integer event id."})

    raw_status = (params.get("status") or "").strip()
    status = None
    if raw_status:
        if raw_status not in set(ApplicationStatus.values):
            raise ValidationError(
                {"status": ("Allowed values: " + ", ".join(ApplicationStatus.values) + ".")}
            )
        status = raw_status

    queryset = ParticipationApplication.objects.select_related(
        "event", "applicant", "assignee", "reviewer"
    )
    if not user.is_super_user():
        queryset = queryset.filter(event__event_organizer_records__user=user).distinct()
    queryset = queryset.filter(
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    )
    if event_id is not None:
        queryset = queryset.filter(event_id=event_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    queryset = queryset.order_by("created_at", "id")

    filters = {
        "date_from": date_from,
        "date_to": date_to,
        "event": event_id,
        "status": status,
    }
    return queryset, filters


def _empty_totals():
    totals = {"total": 0}
    for status_value in ApplicationStatus.values:
        totals[status_value] = 0
    return totals


def build_application_report(user, params):
    """Построить отчёт с агрегатами по статусам, мероприятиям и исполнителям."""

    queryset, filters = _filtered_applications(user, params)
    applications = list(queryset)

    totals = _empty_totals()
    by_event = {}
    by_assignee = {}

    for application in applications:
        totals["total"] += 1
        totals[application.status] += 1

        event = application.event
        event_row = by_event.setdefault(
            event.pk,
            {
                "event": {"id": event.pk, "title": event.title_event},
                "total": 0,
                "pending": 0,
                "approved": 0,
                "rejected": 0,
                "cancelled": 0,
            },
        )
        event_row["total"] += 1
        event_row[application.status] += 1

        if application.assignee_id is not None:
            assignee = application.assignee
            assignee_row = by_assignee.setdefault(
                assignee.pk,
                {
                    "assignee": {
                        "id": assignee.pk,
                        "username": assignee.username,
                        "name": assignee.Name_User,
                        "group": assignee.Number_of_group,
                        "role": assignee.role,
                    },
                    "total": 0,
                    "approved": 0,
                },
            )
            assignee_row["total"] += 1
            if application.status == ApplicationStatus.APPROVED:
                assignee_row["approved"] += 1

    event_rows = sorted(
        by_event.values(),
        key=lambda row: (-row["total"], row["event"]["title"], row["event"]["id"]),
    )
    assignee_rows = sorted(
        by_assignee.values(),
        key=lambda row: (-row["total"], row["assignee"]["username"], row["assignee"]["id"]),
    )

    return {
        "period": {
            "date_from": filters["date_from"].isoformat(),
            "date_to": filters["date_to"].isoformat(),
        },
        "filters": {
            "event": filters["event"],
            "status": filters["status"],
        },
        "totals": totals,
        "by_event": event_rows,
        "by_assignee": assignee_rows,
        "generated_at": timezone.now().isoformat(),
    }


def _local_iso(value):
    return timezone.localtime(value).isoformat() if value else ""


def export_application_report_csv(user, params):
    """Вернуть CSV с построчной выборкой заявок за период."""

    queryset, _filters = _filtered_applications(user, params)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "event",
            "applicant",
            "status",
            "assignee",
            "created_at",
            "decided_at",
            "comment",
        ]
    )
    for application in queryset:
        writer.writerow(
            [
                application.pk,
                application.event.title_event,
                application.applicant.username,
                application.status,
                application.assignee.username if application.assignee else "",
                _local_iso(application.created_at),
                _local_iso(application.decided_at),
                application.decision_comment,
            ]
        )
    return output.getvalue()

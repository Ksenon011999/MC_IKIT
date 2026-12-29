from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from rest_framework import serializers

from backend.add_event.models import Event
from backend.api.serializers import UserBriefSerializer

from .models import (
    ApplicationHistory,
    Notification,
    ParticipationApplication,
    WebhookEndpoint,
)
from .webhooks import WEBHOOK_EVENTS


class ApplicationEventBriefSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="title_event", read_only=True)
    date = serializers.DateField(source="event_date", read_only=True)
    time = serializers.TimeField(source="event_time", read_only=True)
    place = serializers.CharField(source="event_place", read_only=True)
    registered_count = serializers.IntegerField(source="get_registered_count", read_only=True)
    has_questions = serializers.SerializerMethodField()
    organizers = UserBriefSerializer(many=True, read_only=True)

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "date",
            "time",
            "place",
            "registration_closed",
            "max_members",
            "registered_count",
            "has_questions",
            "organizers",
        )
        read_only_fields = fields

    def get_has_questions(self, obj):
        return obj.extra_info.exists()


class ApplicationHistorySerializer(serializers.ModelSerializer):
    actor = UserBriefSerializer(read_only=True, allow_null=True)

    class Meta:
        model = ApplicationHistory
        fields = (
            "id",
            "action",
            "actor",
            "from_status",
            "to_status",
            "comment",
            "created_at",
        )
        read_only_fields = fields


class ApplicationSerializer(serializers.ModelSerializer):
    event = ApplicationEventBriefSerializer(read_only=True)
    applicant = UserBriefSerializer(read_only=True)
    assignee = UserBriefSerializer(read_only=True, allow_null=True)
    reviewer = UserBriefSerializer(read_only=True, allow_null=True)
    history = ApplicationHistorySerializer(many=True, read_only=True)

    class Meta:
        model = ParticipationApplication
        fields = (
            "id",
            "event",
            "applicant",
            "status",
            "motivation",
            "assignee",
            "reviewer",
            "decision_comment",
            "created_at",
            "updated_at",
            "decided_at",
            "history",
        )
        read_only_fields = fields


class ApplicationCreateSerializer(serializers.Serializer):
    event = serializers.PrimaryKeyRelatedField(queryset=Event.objects.all())
    motivation = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=2000,
    )


class ApplicationApproveSerializer(serializers.Serializer):
    assignee = serializers.IntegerField(min_value=1)
    comment = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        max_length=2000,
    )


class ApplicationRejectSerializer(serializers.Serializer):
    comment = serializers.CharField(max_length=2000, allow_blank=False)


class NotificationSerializer(serializers.ModelSerializer):
    application = serializers.IntegerField(source="application_id", read_only=True, allow_null=True)

    class Meta:
        model = Notification
        fields = (
            "id",
            "kind",
            "title",
            "message",
            "application",
            "is_read",
            "created_at",
            "read_at",
        )
        read_only_fields = fields


class WebhookEndpointSerializer(serializers.ModelSerializer):
    url = serializers.CharField(max_length=500)
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=255, default=""
    )
    events = serializers.ListField(
        child=serializers.ChoiceField(choices=WEBHOOK_EVENTS),
        required=False,
        default=list,
    )
    is_active = serializers.BooleanField(required=False, default=True)

    class Meta:
        model = WebhookEndpoint
        fields = (
            "id",
            "url",
            "description",
            "events",
            "secret",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "secret", "created_at", "updated_at")

    def validate_url(self, value):
        value = value.strip()
        validator = URLValidator(schemes=["http", "https"])
        try:
            validator(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError("Enter a valid http or https URL.") from exc
        return value

    def validate_events(self, value):
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Event list contains duplicates.")
        return value

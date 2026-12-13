from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers

from backend.add_event.models import Choice, Event, EventRating, ExtraInfo
from backend.users.models import EventOrganizer

User = get_user_model()


class UserBriefSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="Name_User", read_only=True)
    group = serializers.CharField(source="Number_of_group", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "name", "group", "role")
        read_only_fields = fields


class ChoiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Choice
        fields = ("id", "value")
        read_only_fields = fields


class QuestionSerializer(serializers.ModelSerializer):
    choices = ChoiceSerializer(source="choices_list", many=True, read_only=True)

    class Meta:
        model = ExtraInfo
        fields = (
            "id",
            "question",
            "field_type",
            "allow_multiple",
            "min_team_size",
            "max_team_size",
            "choices",
        )
        read_only_fields = fields


class EventSerializer(serializers.ModelSerializer):
    title = serializers.CharField(source="title_event")
    description = serializers.CharField(source="description_Event")
    place = serializers.CharField(source="event_place")
    date = serializers.DateField(source="event_date")
    time = serializers.TimeField(source="event_time")
    photo = serializers.ImageField(source="Event_photo", required=False, allow_null=True)
    max_members = serializers.IntegerField(min_value=0, required=False, default=0)
    registration_closed = serializers.BooleanField(required=False, default=False)
    registered_count = serializers.IntegerField(source="get_registered_count", read_only=True)
    average_rating = serializers.FloatField(source="average_rate", read_only=True)
    organizers = UserBriefSerializer(many=True, read_only=True)
    questions = QuestionSerializer(source="extra_info", many=True, read_only=True)
    organizer_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        write_only=True,
        required=False,
        queryset=User.objects.filter(role__in=["pro_user", "super_user"]),
    )

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "description",
            "place",
            "date",
            "time",
            "photo",
            "max_members",
            "registration_closed",
            "registered_count",
            "average_rating",
            "organizers",
            "questions",
            "organizer_ids",
        )

    def _sync_organizers(self, event, organizer_ids, request):
        if organizer_ids is None or request is None:
            return

        current_ids = set(
            event.event_organizer_records.exclude(user=request.user).values_list(
                "user_id", flat=True
            )
        )
        new_ids = {organizer.pk for organizer in organizer_ids if organizer != request.user}

        with transaction.atomic():
            EventOrganizer.objects.filter(
                event=event,
                user_id__in=current_ids - new_ids,
            ).delete()
            EventOrganizer.objects.bulk_create(
                [
                    EventOrganizer(
                        user_id=organizer_id,
                        event=event,
                        added_by=request.user,
                    )
                    for organizer_id in new_ids - current_ids
                ],
                ignore_conflicts=True,
            )

    def create(self, validated_data):
        organizer_ids = validated_data.pop("organizer_ids", [])
        request = self.context.get("request")

        with transaction.atomic():
            event = super().create(validated_data)
            if request is not None:
                EventOrganizer.objects.get_or_create(
                    user=request.user,
                    event=event,
                    defaults={"added_by": request.user},
                )
                for organizer in organizer_ids:
                    if organizer != request.user:
                        EventOrganizer.objects.get_or_create(
                            user=organizer,
                            event=event,
                            defaults={"added_by": request.user},
                        )
        return event

    def update(self, instance, validated_data):
        organizer_ids = validated_data.pop("organizer_ids", None)
        request = self.context.get("request")

        with transaction.atomic():
            event = super().update(instance, validated_data)
            self._sync_organizers(event, organizer_ids, request)
        return event


class ReviewSerializer(serializers.ModelSerializer):
    event = serializers.PrimaryKeyRelatedField(read_only=True)
    user = UserBriefSerializer(read_only=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    likes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    dislikes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    created_at = serializers.DateTimeField(source="timestamp", read_only=True)

    class Meta:
        model = EventRating
        fields = ("id", "event", "user", "rating", "likes", "dislikes", "created_at")
        read_only_fields = ("id", "event", "user", "created_at")


class RegistrationSerializer(serializers.Serializer):
    user = UserBriefSerializer(source="*", read_only=True)

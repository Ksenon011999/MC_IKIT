from django.contrib import admin
from django.db.models import Avg

from backend.users.admin import EventOrganizerInline

from .models import Choice, Event, EventRating, ExtraInfo


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 1


class ExtraInfoInline(admin.TabularInline):
    model = ExtraInfo
    extra = 1


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    inlines = [EventOrganizerInline, ExtraInfoInline]
    list_display = ("title_event", "event_date", "event_time", "event_place", "average_rating")
    search_fields = ("title_event", "description_Event")
    list_filter = ("event_date", "event_place")
    fieldsets = (
        (
            "Event Details",
            {
                "fields": (
                    "title_event",
                    "description_Event",
                    "event_date",
                    "event_time",
                    "event_place",
                    "Event_photo",
                )
            },
        ),
        (
            "Additional Settings",
            {"fields": ("max_members", "users_members", "registration_closed")},
        ),
    )

    def average_rating(self, obj):
        result = obj.ratings.aggregate(avg_rating=Avg("rating"))
        return result["avg_rating"] or 0

    average_rating.short_description = "Средний рейтинг"


@admin.register(ExtraInfo)
class ExtraInfoAdmin(admin.ModelAdmin):
    inlines = [ChoiceInline]
    list_display = ("event", "question", "field_type")


admin.site.register(EventRating)
admin.site.register(Choice)

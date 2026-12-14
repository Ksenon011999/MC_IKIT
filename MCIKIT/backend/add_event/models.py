from datetime import time

from django.apps import apps
from django.conf import settings
from django.db import models
from django.db.models import Avg


class Event(models.Model):
    title_event = models.TextField(help_text="Название мероприятия")
    description_Event = models.TextField(help_text="Описание мероприятия")
    event_place = models.TextField(default=None, help_text="Место проведения мероприятия")
    event_date = models.DateField(blank=False, verbose_name="Дата проведения мероприятия")
    event_time = models.TimeField(blank=False, verbose_name="Время начала", default=time(12, 0))
    Event_photo = models.ImageField(upload_to=None, height_field=None, width_field=None)
    max_members = models.PositiveIntegerField(
        blank=True, verbose_name="Максимальное количество участников", default=0
    )
    users_members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="event_members", blank=True
    )
    registration_closed = models.BooleanField(default=False, verbose_name="Регистрация закрыта")
    organizers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        through="users.EventOrganizer",
        through_fields=("event", "user"),
        related_name="events_organized",
        blank=True,
    )

    def __str__(self):
        return self.title_event

    def is_user_registered(self, user):
        """Проверяет, зарегистрирован ли пользователь на мероприятие"""
        if not user.is_authenticated:
            return False
        return self.users_members.filter(pk=user.pk).exists()

    def is_user_organizer(self, user):
        """Проверяет, является ли пользователь организатором мероприятия"""
        if not user.is_authenticated:
            return False
        EventOrganizer = apps.get_model("users", "EventOrganizer")
        return EventOrganizer.objects.filter(event=self, user=user).exists()

    def get_registered_count(self):
        """Возвращает количество зарегистрированных участников"""
        return self.users_members.count()

    def has_free_slots(self, count=1):
        """Проверяет, хватает ли мест для ``count`` новых участников."""
        if self.max_members == 0:
            return True
        return self.get_registered_count() + count <= self.max_members

    def get_organizers(self):
        """Возвращает список всех организаторов мероприятия"""
        EventOrganizer = apps.get_model("users", "EventOrganizer")
        return EventOrganizer.objects.filter(event=self).select_related("user")

    def add_organizer(self, user, added_by):
        """Добавляет нового организатора к мероприятию"""
        if not self.is_user_organizer(user):
            EventOrganizer = apps.get_model("users", "EventOrganizer")
            EventOrganizer.objects.create(user=user, event=self, added_by=added_by)

    def remove_organizer(self, user):
        """Удаляет организатора из мероприятия"""
        EventOrganizer = apps.get_model("users", "EventOrganizer")
        EventOrganizer.objects.filter(event=self, user=user).delete()

    def average_rate(self):
        """Возвращает среднюю оценку мероприятия"""
        result = self.ratings.aggregate(avg_rating=Avg("rating"))
        return result["avg_rating"] or 0

    class Meta:
        verbose_name = "Мероприятие"


class EventRating(models.Model):
    RATE_CHOICES = (
        (1, "1"),
        (2, "2"),
        (3, "3"),
        (4, "4"),
        (5, "5"),
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_ratings"
    )
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="ratings")
    rating = models.PositiveSmallIntegerField(choices=RATE_CHOICES)
    likes = models.TextField(verbose_name="Что вам понравилось", blank=True, null=True)
    dislikes = models.TextField(verbose_name="Что вам не понравилось", blank=True, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "event")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1, rating__lte=5),
                name="eventrating_rating_between_1_and_5",
            )
        ]

    def __str__(self):
        return f"{self.user.Name_User} rated {self.event.title_event} with {self.rating}"


class ExtraInfo(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="extra_info")
    question = models.TextField(verbose_name="Вопрос", blank=True, null=True)
    field_type = models.CharField(
        max_length=50,
        verbose_name="Тип вопроса",
        choices=[
            ("text", "Открытый вопрос"),
            ("choice", "Вопрос с вариантами ответа"),
            ("team", "Добавление команды"),
        ],
    )
    allow_multiple = models.BooleanField(
        default=False, verbose_name="Разрешить выбор нескольких вариантов"
    )
    min_team_size = models.PositiveIntegerField(
        verbose_name="Минимальный размер команды", null=True, blank=True
    )
    max_team_size = models.PositiveIntegerField(
        verbose_name="Максимальный размер команды", null=True, blank=True
    )

    @property
    def is_team_question(self):
        return self.field_type == "team"

    @property
    def has_team_limits(self):
        return self.is_team_question and (
            self.min_team_size is not None or self.max_team_size is not None
        )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    (models.Q(min_team_size__isnull=True) | models.Q(min_team_size__gte=1))
                    & (models.Q(max_team_size__isnull=True) | models.Q(max_team_size__gte=1))
                    & (
                        models.Q(min_team_size__isnull=True)
                        | models.Q(max_team_size__isnull=True)
                        | models.Q(min_team_size__lte=models.F("max_team_size"))
                    )
                ),
                name="extrainfo_team_sizes_valid",
            )
        ]

    def __str__(self):
        return f"{self.event.title_event} - {self.question}"


class UserAnswer(models.Model):
    user = models.ForeignKey("users.User", on_delete=models.CASCADE, null=True, blank=True)
    extra_info = models.ForeignKey(ExtraInfo, on_delete=models.CASCADE, null=True, blank=True)
    answer = models.TextField(blank=True, null=True)
    is_team_captain = models.BooleanField(default=False)
    team_name = models.CharField(
        max_length=100, blank=True, null=True, verbose_name="Название команды"
    )
    team_members = models.ManyToManyField("users.User", blank=True, related_name="team_memberships")

    def __str__(self):
        user_name = self.user.Name_User if self.user else "Anonymous"
        question = self.extra_info.question if self.extra_info else "Без вопроса"
        return f"{user_name} - {question}"


class Choice(models.Model):
    extra_info = models.ForeignKey(ExtraInfo, on_delete=models.CASCADE, related_name="choices_list")
    value = models.CharField(max_length=200, verbose_name="Вариант ответа")

    def __str__(self):
        return self.value

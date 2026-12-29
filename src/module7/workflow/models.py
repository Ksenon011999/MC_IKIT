from django.conf import settings
from django.db import models
from django.db.models import Q


class ApplicationStatus(models.TextChoices):
    PENDING = "pending", "На согласовании"
    APPROVED = "approved", "Одобрена"
    REJECTED = "rejected", "Отклонена"
    CANCELLED = "cancelled", "Отозвана"


ACTIVE_STATUSES = (ApplicationStatus.PENDING, ApplicationStatus.APPROVED)


class ParticipationApplication(models.Model):
    event = models.ForeignKey(
        "add_event.Event",
        on_delete=models.CASCADE,
        related_name="applications",
        verbose_name="Мероприятие",
    )
    applicant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="participation_applications",
        verbose_name="Заявитель",
    )
    status = models.CharField(
        max_length=16,
        choices=ApplicationStatus.choices,
        default=ApplicationStatus.PENDING,
        verbose_name="Статус",
    )
    motivation = models.TextField(blank=True, default="", verbose_name="Мотивация")
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_applications",
        verbose_name="Исполнитель",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_applications",
        verbose_name="Ответственный за решение",
    )
    decision_comment = models.TextField(blank=True, default="", verbose_name="Комментарий")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Создана")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Обновлена")
    decided_at = models.DateTimeField(null=True, blank=True, verbose_name="Решение принято")

    class Meta:
        verbose_name = "Заявка на участие"
        verbose_name_plural = "Заявки на участие"
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=ApplicationStatus.values),
                name="application_status_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(status=ApplicationStatus.APPROVED)
                    | (Q(assignee__isnull=False) & Q(decided_at__isnull=False))
                ),
                name="application_approved_has_assignee_and_decision",
            ),
            models.UniqueConstraint(
                fields=("event", "applicant"),
                condition=Q(status__in=ACTIVE_STATUSES),
                name="unique_active_application_per_event",
            ),
        ]

    def __str__(self):
        return f"{self.applicant} → {self.event} ({self.status})"


class ApplicationHistory(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "Создана"
        APPROVED = "approved", "Одобрена"
        REJECTED = "rejected", "Отклонена"
        CANCELLED = "cancelled", "Отозвана"

    application = models.ForeignKey(
        ParticipationApplication, on_delete=models.CASCADE, related_name="history"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="application_history",
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    from_status = models.CharField(max_length=16, blank=True, default="")
    to_status = models.CharField(max_length=16, choices=ApplicationStatus.choices)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "История заявки"
        verbose_name_plural = "История заявок"
        ordering = ("created_at", "id")

    def __str__(self):
        return f"{self.application_id}: {self.action}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        APPLICATION_CREATED = "application_created", "Новая заявка"
        STATUS_CHANGED = "status_changed", "Статус заявки изменён"
        ASSIGNED = "assigned", "Назначена заявка"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="Получатель",
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    title = models.CharField(max_length=255)
    message = models.TextField()
    application = models.ForeignKey(
        ParticipationApplication,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Уведомление"
        verbose_name_plural = "Уведомления"
        ordering = ("-created_at", "-id")
        indexes = [models.Index(fields=("user", "is_read"), name="notification_user_read_idx")]

    def __str__(self):
        return f"{self.user}: {self.title}"


class WebhookEndpoint(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="webhook_endpoints",
        verbose_name="Владелец",
    )
    url = models.URLField(max_length=500, verbose_name="URL получения")
    description = models.CharField(max_length=255, blank=True, default="")
    events = models.JSONField(default=list, blank=True, verbose_name="События")
    secret = models.CharField(max_length=64, verbose_name="Секрет подписи")
    is_active = models.BooleanField(default=True, verbose_name="Активна")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Webhook-подписка"
        verbose_name_plural = "Webhook-подписки"
        ordering = ("-created_at", "-id")

    def __str__(self):
        return self.url


class WebhookDelivery(models.Model):
    endpoint = models.ForeignKey(
        WebhookEndpoint, on_delete=models.CASCADE, related_name="deliveries"
    )
    event = models.CharField(max_length=64)
    payload = models.JSONField(default=dict)
    response_status = models.IntegerField(null=True, blank=True)
    success = models.BooleanField(default=False)
    error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Доставка webhook"
        verbose_name_plural = "Доставки webhook"
        ordering = ("-created_at", "-id")

    def __str__(self):
        return f"{self.event} → {self.endpoint_id} ({'ok' if self.success else 'error'})"

"""Webhook-уведомления о событиях заявок.

Доставка выполняется после успешного коммита транзакции через
``transaction.on_commit``. Ошибки сети и HTTP фиксируются в журнале доставок
и не отменяют уже сохранённую бизнес-операцию.
"""

import contextlib
import hashlib
import hmac
import json
import logging
import secrets
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import WebhookDelivery, WebhookEndpoint

logger = logging.getLogger(__name__)

WEBHOOK_EVENTS = (
    "application.created",
    "application.approved",
    "application.rejected",
    "application.cancelled",
)


def webhooks_enabled():
    return bool(getattr(settings, "MODULE7_WEBHOOKS_ENABLED", True))


def generate_secret():
    return secrets.token_hex(32)


def sign_payload(secret, body):
    """Вернуть HMAC-SHA256 подпись тела запроса в hex."""

    if isinstance(body, str):
        body = body.encode("utf-8")
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _endpoint_matches(endpoint, event_name):
    events = endpoint.events or []
    return not events or event_name in events


def build_payload(delivery_id, event_name, data):
    return {
        "id": str(delivery_id),
        "event": event_name,
        "created_at": timezone.now().isoformat(),
        "data": data,
    }


def dispatch_webhook_event(event_name, data):
    """Запланировать доставку события активным подпискам.

    Вызывается внутри транзакции бизнес-операции. Запись ``WebhookDelivery``
    создаётся в той же транзакции, поэтому при её откате журнал и доставка не
    сохраняются. Сама отправка выполняется в ``on_commit``.
    """

    if not webhooks_enabled():
        return []

    delivery_ids = []
    endpoints = list(WebhookEndpoint.objects.filter(is_active=True).order_by("pk"))
    for endpoint in endpoints:
        if not _endpoint_matches(endpoint, event_name):
            continue
        delivery = WebhookDelivery.objects.create(
            endpoint=endpoint,
            event=event_name,
            payload={},
        )
        delivery.payload = build_payload(delivery.pk, event_name, data)
        delivery.save(update_fields=["payload"])
        delivery_ids.append(delivery.pk)
        transaction.on_commit(lambda delivery_id=delivery.pk: deliver_delivery(delivery_id))
    return delivery_ids


def _record_result(delivery_id, *, response_status, success, error=""):
    WebhookDelivery.objects.filter(pk=delivery_id).update(
        response_status=response_status,
        success=success,
        error=error[:1000],
        delivered_at=timezone.now(),
    )


def deliver_delivery(delivery_id):
    """Отправить подготовленную доставку и зафиксировать результат."""

    if not webhooks_enabled():
        return None

    try:
        delivery = WebhookDelivery.objects.select_related("endpoint").get(pk=delivery_id)
    except WebhookDelivery.DoesNotExist:
        return None

    endpoint = delivery.endpoint
    if not endpoint.is_active:
        _record_result(
            delivery.pk,
            response_status=None,
            success=False,
            error="Webhook endpoint is inactive.",
        )
        return False

    body = json.dumps(delivery.payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = sign_payload(endpoint.secret, body)
    request = Request(  # noqa: S310 - URL scheme is validated to http/https on save
        endpoint.url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "MCIKIT-Webhook/1.0",
            "X-Webhook-Event": delivery.event,
            "X-Webhook-Delivery": str(delivery.pk),
            "X-Webhook-Signature": f"sha256={signature}",
        },
    )
    timeout = float(getattr(settings, "MODULE7_WEBHOOK_TIMEOUT", 5))
    response_status = None
    success = False
    error = ""
    try:
        with urlopen(request, timeout=timeout) as response:  # noqa: S310  # nosec B310
            response_status = getattr(response, "status", None) or response.getcode()
            status_code = int(response_status)
            success = 200 <= status_code < 300
            response_status = status_code
            if not success:
                error = f"Unexpected HTTP status {status_code}."
    except HTTPError as exc:
        response_status = exc.code
        error = f"HTTP {exc.code}: {exc.reason}"
        with contextlib.suppress(Exception):  # pragma: no cover - defensive close
            exc.close()
    except (URLError, OSError, ValueError) as exc:
        error = str(exc)
    except Exception as exc:  # pragma: no cover - defensive isolation
        logger.exception("Unexpected webhook delivery error")
        error = str(exc)

    _record_result(
        delivery.pk,
        response_status=response_status,
        success=success,
        error=error,
    )
    return success

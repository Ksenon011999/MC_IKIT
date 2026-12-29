import csv
import hashlib
import hmac
import io
import json
from datetime import date, datetime, time
from unittest import mock
from urllib.error import HTTPError, URLError

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from backend.add_event.models import Event, ExtraInfo
from backend.users.models import EventOrganizer

from .models import (
    ApplicationHistory,
    Notification,
    ParticipationApplication,
    WebhookDelivery,
    WebhookEndpoint,
)
from .services import (
    approve_application,
    cancel_application,
    reject_application,
    submit_application,
)

User = get_user_model()


class FakeResponse:
    def __init__(self, status=204):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def getcode(self):
        return self.status


@override_settings(MODULE7_WEBHOOKS_ENABLED=True, MODULE7_WEBHOOK_TIMEOUT=1)
class WorkflowTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.superuser = User.objects.create_user(
            username="super",
            password="pass12345",
            Name_User="Super User",
            Number_of_group="IKIT-0",
            role="super_user",
        )
        cls.organizer = User.objects.create_user(
            username="organizer",
            password="pass12345",
            Name_User="Organizer One",
            Number_of_group="IKIT-1",
            role="pro_user",
        )
        cls.organizer2 = User.objects.create_user(
            username="organizer2",
            password="pass12345",
            Name_User="Organizer Two",
            Number_of_group="IKIT-2",
            role="pro_user",
        )
        cls.assignee = User.objects.create_user(
            username="assignee",
            password="pass12345",
            Name_User="Assignee Pro",
            Number_of_group="IKIT-3",
            role="pro_user",
        )
        cls.regular = User.objects.create_user(
            username="regular",
            password="pass12345",
            Name_User="Regular User",
            Number_of_group="IKIT-4",
            role="user",
        )
        cls.regular2 = User.objects.create_user(
            username="regular2",
            password="pass12345",
            Name_User="Regular Two",
            Number_of_group="IKIT-5",
            role="user",
        )
        cls.outsider = User.objects.create_user(
            username="outsider",
            password="pass12345",
            Name_User="Outsider User",
            Number_of_group="IKIT-6",
            role="user",
        )
        cls.event = Event.objects.create(
            title_event="Event One",
            description_Event="Description one",
            event_place="Hall 1",
            event_date=date(2030, 5, 1),
            event_time=time(18, 0),
            max_members=5,
        )
        EventOrganizer.objects.create(user=cls.organizer, event=cls.event, added_by=cls.organizer)
        cls.event2 = Event.objects.create(
            title_event="Event Two",
            description_Event="Description two",
            event_place="Hall 2",
            event_date=date(2030, 6, 1),
            event_time=time(19, 0),
            max_members=10,
        )
        EventOrganizer.objects.create(
            user=cls.organizer2, event=cls.event2, added_by=cls.organizer2
        )
        cls.closed_event = Event.objects.create(
            title_event="Closed Event",
            description_Event="Closed",
            event_place="Hall 3",
            event_date=date(2030, 7, 1),
            event_time=time(12, 0),
            registration_closed=True,
        )
        EventOrganizer.objects.create(
            user=cls.organizer, event=cls.closed_event, added_by=cls.organizer
        )
        cls.extra_event = Event.objects.create(
            title_event="Extra Event",
            description_Event="With questions",
            event_place="Hall 4",
            event_date=date(2030, 8, 1),
            event_time=time(12, 0),
        )
        EventOrganizer.objects.create(
            user=cls.organizer, event=cls.extra_event, added_by=cls.organizer
        )
        ExtraInfo.objects.create(
            event=cls.extra_event,
            question="Why?",
            field_type="text",
        )

    def client_for(self, user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user=user)
        return client

    def create_webhook(self, owner=None, **kwargs):
        defaults = {
            "owner": owner or self.organizer,
            "url": "http://example.test/hook",
            "description": "Test hook",
            "events": [],
            "secret": "a" * 64,
        }
        defaults.update(kwargs)
        return WebhookEndpoint.objects.create(**defaults)


class ApplicationSubmissionTests(WorkflowTestBase):
    def test_submit_application_creates_pending_history_notification_and_webhook(self):
        endpoint = self.create_webhook(owner=self.organizer, events=[])

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/",
                {"event": self.event.pk, "motivation": "Хочу участвовать"},
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        data = response.data
        self.assertEqual(data["status"], "pending")
        self.assertEqual(data["event"]["id"], self.event.pk)
        self.assertEqual(data["applicant"]["id"], self.regular.pk)
        self.assertEqual(data["motivation"], "Хочу участвовать")
        self.assertIsNone(data["assignee"])
        self.assertEqual(len(data["history"]), 1)
        self.assertEqual(data["history"][0]["action"], "created")
        self.assertIn("/api/v1/applications/", response["Location"])

        application = ParticipationApplication.objects.get(pk=data["id"])
        self.assertEqual(application.event_id, self.event.pk)
        self.assertEqual(application.applicant_id, self.regular.pk)
        self.assertFalse(self.event.users_members.filter(pk=self.regular.pk).exists())

        notification = Notification.objects.get(
            user=self.organizer, kind=Notification.Kind.APPLICATION_CREATED
        )
        self.assertEqual(notification.application_id, application.pk)
        self.assertFalse(notification.is_read)
        self.assertEqual(
            Notification.objects.filter(user=self.regular).count(),
            0,
        )

        delivery = WebhookDelivery.objects.get(endpoint=endpoint)
        self.assertEqual(delivery.event, "application.created")
        self.assertTrue(delivery.success)
        self.assertEqual(delivery.response_status, 204)
        self.assertEqual(delivery.error, "")
        self.assertIsNotNone(delivery.delivered_at)
        self.assertEqual(delivery.payload["event"], "application.created")
        self.assertEqual(delivery.payload["data"]["id"], application.pk)

        mocked_urlopen.assert_called_once()
        request = mocked_urlopen.call_args.args[0]
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers["x-webhook-event"], "application.created")
        self.assertEqual(headers["x-webhook-delivery"], str(delivery.pk))
        expected = hmac.new(
            endpoint.secret.encode("utf-8"), request.data, hashlib.sha256
        ).hexdigest()
        self.assertEqual(headers["x-webhook-signature"], f"sha256={expected}")
        body = json.loads(request.data.decode("utf-8"))
        self.assertEqual(body["event"], "application.created")
        self.assertEqual(body["id"], str(delivery.pk))

    def test_duplicate_active_application_returns_409_without_side_effects(self):
        client = self.client_for(self.regular)
        endpoint = self.create_webhook(owner=self.organizer)

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            first = client.post("/api/v1/applications/", {"event": self.event.pk}, format="json")
            counts = (
                ParticipationApplication.objects.count(),
                ApplicationHistory.objects.count(),
                Notification.objects.count(),
                WebhookDelivery.objects.count(),
            )
            second = client.post(
                "/api/v1/applications/",
                {"event": self.event.pk, "motivation": "Again"},
                format="json",
            )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 409)
        self.assertIn("application/problem+json", second["Content-Type"])
        self.assertEqual(second.data["status"], 409)
        self.assertEqual(
            counts,
            (
                ParticipationApplication.objects.count(),
                ApplicationHistory.objects.count(),
                Notification.objects.count(),
                WebhookDelivery.objects.count(),
            ),
        )
        self.assertEqual(mocked_urlopen.call_count, 1)
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=endpoint).count(), 1)

    def test_approval_errors_do_not_create_application_or_notifications(self):
        full_event = Event.objects.create(
            title_event="Full",
            description_Event="Full",
            event_place="Hall",
            event_date=date(2030, 9, 1),
            event_time=time(12, 0),
            max_members=1,
        )
        full_event.users_members.add(self.regular2)
        EventOrganizer.objects.create(
            user=self.organizer, event=full_event, added_by=self.organizer
        )

        member_event = Event.objects.create(
            title_event="Member",
            description_Event="Already member",
            event_place="Hall",
            event_date=date(2030, 9, 2),
            event_time=time(12, 0),
        )
        member_event.users_members.add(self.regular)
        EventOrganizer.objects.create(
            user=self.organizer, event=member_event, added_by=self.organizer
        )

        endpoint = self.create_webhook(owner=self.organizer)
        client = self.client_for(self.regular)
        cases = [
            (self.closed_event, self.regular, 409),
            (self.extra_event, self.regular, 422),
            (full_event, self.regular, 409),
            (member_event, self.regular, 409),
        ]
        for event, user, expected_status in cases:
            with self.subTest(event=event.title_event):
                response = self.client_for(user).post(
                    "/api/v1/applications/", {"event": event.pk}, format="json"
                )
                self.assertEqual(response.status_code, expected_status)
                self.assertIn("application/problem+json", response["Content-Type"])
                self.assertEqual(ParticipationApplication.objects.count(), 0)
                self.assertEqual(ApplicationHistory.objects.count(), 0)
                self.assertEqual(Notification.objects.count(), 0)
                self.assertEqual(WebhookDelivery.objects.count(), 0)

        with self.subTest("unknown event"):
            response = client.post("/api/v1/applications/", {"event": 999999}, format="json")
            self.assertEqual(response.status_code, 422)
            self.assertIn("event", response.data["errors"])
            self.assertEqual(ParticipationApplication.objects.count(), 0)
            self.assertEqual(Notification.objects.count(), 0)
            self.assertEqual(WebhookDelivery.objects.count(), 0)

        with self.subTest("too long motivation"):
            response = client.post(
                "/api/v1/applications/",
                {"event": self.event.pk, "motivation": "x" * 2001},
                format="json",
            )
            self.assertEqual(response.status_code, 422)
            self.assertIn("motivation", response.data["errors"])
            self.assertEqual(ParticipationApplication.objects.count(), 0)
            self.assertEqual(Notification.objects.count(), 0)
            self.assertEqual(WebhookDelivery.objects.count(), 0)

        self.assertEqual(WebhookDelivery.objects.filter(endpoint=endpoint).count(), 0)

    def test_unauthenticated_access_returns_401_problem(self):
        client = APIClient()
        for path in (
            "/api/v1/applications/",
            "/api/v1/notifications/",
            "/api/v1/reports/applications/",
            "/api/v1/webhooks/",
        ):
            with self.subTest(path=path):
                response = client.get(path)
                self.assertEqual(response.status_code, 401)
                self.assertIn("application/problem+json", response["Content-Type"])
                self.assertEqual(response["WWW-Authenticate"], "X-API-Key")


class ApplicationApprovalTests(WorkflowTestBase):
    def _create_application(self, applicant=None, event=None):
        return submit_application(applicant or self.regular, event or self.event, "Мотивация")

    def test_organizer_approves_with_assignee_and_notifies_both_users(self):
        application = self._create_application()
        endpoint = self.create_webhook(owner=self.organizer, events=["application.approved"])
        applicant_before = Notification.objects.filter(user=self.regular).count()
        assignee_before = Notification.objects.filter(user=self.assignee).count()

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(200)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/approve/",
                {"assignee": self.assignee.pk, "comment": "Назначен куратором"},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["assignee"]["id"], self.assignee.pk)
        self.assertEqual(response.data["reviewer"]["id"], self.organizer.pk)
        self.assertEqual(response.data["decision_comment"], "Назначен куратором")
        self.assertIsNotNone(response.data["decided_at"])
        self.assertEqual(response.data["history"][-1]["action"], "approved")

        application.refresh_from_db()
        self.assertEqual(application.status, "approved")
        self.assertTrue(self.event.users_members.filter(pk=self.regular.pk).exists())

        applicant_notification = (
            Notification.objects.filter(user=self.regular, kind=Notification.Kind.STATUS_CHANGED)
            .order_by("-id")
            .first()
        )
        self.assertEqual(applicant_notification.title, "Заявка одобрена")
        self.assertIn("Назначен куратором", applicant_notification.message)
        self.assertEqual(applicant_notification.application_id, application.pk)
        self.assertEqual(
            Notification.objects.filter(user=self.regular).count(), applicant_before + 1
        )
        assigned_notification = (
            Notification.objects.filter(user=self.assignee, kind=Notification.Kind.ASSIGNED)
            .order_by("-id")
            .first()
        )
        self.assertEqual(assigned_notification.title, "Вам назначена заявка")
        self.assertEqual(
            Notification.objects.filter(user=self.assignee).count(), assignee_before + 1
        )

        delivery = WebhookDelivery.objects.get(endpoint=endpoint)
        self.assertEqual(delivery.event, "application.approved")
        self.assertTrue(delivery.success)
        self.assertEqual(delivery.payload["data"]["assignee"]["id"], self.assignee.pk)
        mocked_urlopen.assert_called_once()

    def test_super_user_can_approve_any_application(self):
        application = self._create_application()
        response = self.client_for(self.superuser).post(
            f"/api/v1/applications/{application.pk}/approve/",
            {"assignee": self.assignee.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["reviewer"]["id"], self.superuser.pk)

    def test_approve_validation_errors_and_permissions_have_no_side_effects(self):
        application = self._create_application()
        endpoint = self.create_webhook(
            owner=self.organizer, events=["application.approved", "application.rejected"]
        )
        baseline_notifications = Notification.objects.count()
        baseline_history = ApplicationHistory.objects.count()
        baseline_deliveries = WebhookDelivery.objects.count()

        cases = [
            (self.regular, {"assignee": self.assignee.pk}, 403),
            (self.outsider, {"assignee": self.assignee.pk}, 403),
            (self.organizer, {}, 422),
            (self.organizer, {"assignee": self.regular.pk}, 422),
            (self.organizer, {"assignee": self.outsider.pk}, 422),
            (self.organizer, {"assignee": 999999}, 422),
            (self.organizer, {"assignee": "abc"}, 422),
            (self.organizer, {"assignee": self.assignee.pk, "comment": "x" * 2001}, 422),
        ]
        for actor, payload, expected_status in cases:
            with self.subTest(actor=actor.username, payload=payload):
                response = self.client_for(actor).post(
                    f"/api/v1/applications/{application.pk}/approve/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, expected_status)
                self.assertIn("application/problem+json", response["Content-Type"])
                application.refresh_from_db()
                self.assertEqual(application.status, "pending")
                self.assertEqual(Notification.objects.count(), baseline_notifications)
                self.assertEqual(ApplicationHistory.objects.count(), baseline_history)
                self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)
                self.assertFalse(self.event.users_members.filter(pk=self.regular.pk).exists())

        with self.subTest("not found"):
            response = self.client_for(self.organizer).post(
                "/api/v1/applications/999999/approve/",
                {"assignee": self.assignee.pk},
                format="json",
            )
            self.assertEqual(response.status_code, 404)
            self.assertEqual(Notification.objects.count(), baseline_notifications)
            self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)

        with self.subTest("closed registration"):
            self.event.registration_closed = True
            self.event.save(update_fields=["registration_closed"])
            response = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/approve/",
                {"assignee": self.assignee.pk},
                format="json",
            )
            self.assertEqual(response.status_code, 409)
            self.assertEqual(Notification.objects.count(), baseline_notifications)
            self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)
            self.event.registration_closed = False
            self.event.save(update_fields=["registration_closed"])

        with self.subTest("no free slots"):
            self.event.max_members = 1
            self.event.save(update_fields=["max_members"])
            self.event.users_members.add(self.regular2)
            try:
                response = self.client_for(self.organizer).post(
                    f"/api/v1/applications/{application.pk}/approve/",
                    {"assignee": self.assignee.pk},
                    format="json",
                )
                self.assertEqual(response.status_code, 409)
                self.assertEqual(Notification.objects.count(), baseline_notifications)
                self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)
            finally:
                self.event.users_members.remove(self.regular2)

        self.assertEqual(WebhookDelivery.objects.filter(endpoint=endpoint).count(), 0)

    def test_reject_requires_reason_and_notifies_applicant(self):
        application = self._create_application()
        endpoint = self.create_webhook(owner=self.organizer, events=["application.rejected"])
        baseline_notifications = Notification.objects.count()
        baseline_deliveries = WebhookDelivery.objects.count()

        invalid_cases = [
            (self.regular, {"comment": "Недостаточно данных"}, 403),
            (self.outsider, {"comment": "Недостаточно данных"}, 403),
            (self.organizer, {}, 422),
            (self.organizer, {"comment": "   "}, 422),
            (self.organizer, {"comment": "x" * 2001}, 422),
        ]
        for actor, payload, expected_status in invalid_cases:
            with self.subTest(actor=actor.username, payload=payload):
                response = self.client_for(actor).post(
                    f"/api/v1/applications/{application.pk}/reject/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, expected_status)
                application.refresh_from_db()
                self.assertEqual(application.status, "pending")
                self.assertEqual(Notification.objects.count(), baseline_notifications)
                self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/reject/",
                {"comment": "Не указаны контактные данные"},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "rejected")
        self.assertEqual(response.data["reviewer"]["id"], self.organizer.pk)
        self.assertEqual(response.data["decision_comment"], "Не указаны контактные данные")
        application.refresh_from_db()
        self.assertEqual(application.status, "rejected")
        self.assertFalse(self.event.users_members.filter(pk=self.regular.pk).exists())

        notification = (
            Notification.objects.filter(user=self.regular, kind=Notification.Kind.STATUS_CHANGED)
            .order_by("-id")
            .first()
        )
        self.assertEqual(notification.title, "Заявка отклонена")
        self.assertIn("Не указаны контактные данные", notification.message)
        delivery = WebhookDelivery.objects.get(endpoint=endpoint)
        self.assertEqual(delivery.event, "application.rejected")
        self.assertTrue(delivery.success)
        mocked_urlopen.assert_called_once()

        with self.subTest("repeated decision conflict"):
            counts_before = (
                Notification.objects.count(),
                ApplicationHistory.objects.count(),
                WebhookDelivery.objects.count(),
            )
            again = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/reject/",
                {"comment": "Ещё раз"},
                format="json",
            )
            self.assertEqual(again.status_code, 409)
            approve = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/approve/",
                {"assignee": self.assignee.pk},
                format="json",
            )
            self.assertEqual(approve.status_code, 409)
            self.assertEqual(
                counts_before,
                (
                    Notification.objects.count(),
                    ApplicationHistory.objects.count(),
                    WebhookDelivery.objects.count(),
                ),
            )

        with self.subTest("reapply after rejection is allowed"):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/", {"event": self.event.pk}, format="json"
            )
            self.assertEqual(response.status_code, 201)

    def test_cancel_only_by_applicant_while_pending(self):
        application = self._create_application()
        endpoint = self.create_webhook(owner=self.organizer, events=["application.cancelled"])
        baseline_notifications = Notification.objects.count()
        baseline_deliveries = WebhookDelivery.objects.count()

        for actor in (self.organizer, self.outsider):
            with self.subTest(actor=actor.username):
                response = self.client_for(actor).post(
                    f"/api/v1/applications/{application.pk}/cancel/",
                    {},
                    format="json",
                )
                self.assertEqual(response.status_code, 403)
                application.refresh_from_db()
                self.assertEqual(application.status, "pending")
                self.assertEqual(Notification.objects.count(), baseline_notifications)
                self.assertEqual(WebhookDelivery.objects.count(), baseline_deliveries)

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.regular).post(
                f"/api/v1/applications/{application.pk}/cancel/",
                {},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "cancelled")
        self.assertIsNotNone(response.data["decided_at"])
        self.assertEqual(response.data["history"][-1]["action"], "cancelled")
        application.refresh_from_db()
        self.assertEqual(application.status, "cancelled")
        self.assertFalse(self.event.users_members.filter(pk=self.regular.pk).exists())
        notification = (
            Notification.objects.filter(user=self.organizer, kind=Notification.Kind.STATUS_CHANGED)
            .order_by("-id")
            .first()
        )
        self.assertEqual(notification.title, "Заявка отозвана")
        delivery = WebhookDelivery.objects.get(endpoint=endpoint)
        self.assertEqual(delivery.event, "application.cancelled")
        self.assertTrue(delivery.success)
        mocked_urlopen.assert_called_once()

        with self.subTest("second cancel and approve conflict"):
            again = self.client_for(self.regular).post(
                f"/api/v1/applications/{application.pk}/cancel/", {}, format="json"
            )
            self.assertEqual(again.status_code, 409)
            approve = self.client_for(self.organizer).post(
                f"/api/v1/applications/{application.pk}/approve/",
                {"assignee": self.assignee.pk},
                format="json",
            )
            self.assertEqual(approve.status_code, 409)

        with self.subTest("reapply after cancellation is allowed"):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/", {"event": self.event.pk}, format="json"
            )
            self.assertEqual(response.status_code, 201)

    def test_cancel_approved_application_returns_409(self):
        application = self._create_application()
        response = self.client_for(self.organizer).post(
            f"/api/v1/applications/{application.pk}/approve/",
            {"assignee": self.assignee.pk},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        cancel = self.client_for(self.regular).post(
            f"/api/v1/applications/{application.pk}/cancel/", {}, format="json"
        )
        self.assertEqual(cancel.status_code, 409)


class ApplicationVisibilityTests(WorkflowTestBase):
    def setUp(self):
        self.app1 = submit_application(self.regular, self.event, "App one")
        self.app2 = submit_application(self.regular2, self.event2, "App two")
        self.app3 = approve_application(
            submit_application(self.outsider, self.event2, "App three").pk,
            self.organizer2,
            self.assignee.pk,
            "Approved",
        )

    def test_list_visibility_and_scopes(self):
        regular_client = self.client_for(self.regular)
        response = regular_client.get("/api/v1/applications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["results"]], [self.app1.pk])

        response = regular_client.get("/api/v1/applications/", {"scope": "my"})
        self.assertEqual([item["id"] for item in response.data["results"]], [self.app1.pk])
        response = regular_client.get("/api/v1/applications/", {"scope": "assigned"})
        self.assertEqual(response.data["results"], [])
        response = regular_client.get("/api/v1/applications/", {"scope": "incoming"})
        self.assertEqual(response.data["results"], [])

        organizer_response = self.client_for(self.organizer).get(
            "/api/v1/applications/", {"scope": "incoming"}
        )
        self.assertEqual(
            [item["id"] for item in organizer_response.data["results"]], [self.app1.pk]
        )
        all_organizer = self.client_for(self.organizer).get("/api/v1/applications/")
        self.assertEqual([item["id"] for item in all_organizer.data["results"]], [self.app1.pk])

        assignee_client = self.client_for(self.assignee)
        assigned = assignee_client.get("/api/v1/applications/", {"scope": "assigned"})
        self.assertEqual([item["id"] for item in assigned.data["results"]], [self.app3.pk])
        assignee_all = assignee_client.get("/api/v1/applications/")
        self.assertEqual([item["id"] for item in assignee_all.data["results"]], [self.app3.pk])

        super_client = self.client_for(self.superuser)
        all_response = super_client.get("/api/v1/applications/")
        self.assertEqual(all_response.data["count"], 3)
        self.assertEqual(
            sorted(item["id"] for item in all_response.data["results"]),
            sorted([self.app1.pk, self.app2.pk, self.app3.pk]),
        )
        incoming_super = super_client.get("/api/v1/applications/", {"scope": "incoming"})
        self.assertEqual(incoming_super.data["count"], 3)

    def test_filters_and_parameter_validation(self):
        super_client = self.client_for(self.superuser)
        response = super_client.get("/api/v1/applications/", {"status": "approved"})
        self.assertEqual([item["id"] for item in response.data["results"]], [self.app3.pk])

        response = super_client.get("/api/v1/applications/", {"event": self.event2.pk})
        self.assertEqual(
            sorted(item["id"] for item in response.data["results"]),
            sorted([self.app2.pk, self.app3.pk]),
        )

        response = super_client.get(
            "/api/v1/applications/", {"status": "pending", "event": self.event.pk}
        )
        self.assertEqual([item["id"] for item in response.data["results"]], [self.app1.pk])

        response = super_client.get("/api/v1/applications/", {"scope": "bad"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("scope", response.data["errors"])
        response = super_client.get("/api/v1/applications/", {"status": "bad"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("status", response.data["errors"])
        response = super_client.get("/api/v1/applications/", {"event": "abc"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("event", response.data["errors"])
        response = super_client.get("/api/v1/applications/", {"page_size": 101})
        self.assertEqual(response.status_code, 422)
        self.assertIn("page_size", response.data["errors"])

    def test_retrieve_permissions(self):
        detail_url = f"/api/v1/applications/{self.app2.pk}/"
        self.assertEqual(self.client_for(self.regular).get(detail_url).status_code, 403)
        self.assertEqual(self.client_for(self.outsider).get(detail_url).status_code, 403)
        self.assertEqual(self.client_for(self.organizer).get(detail_url).status_code, 403)
        self.assertEqual(self.client_for(self.organizer2).get(detail_url).status_code, 200)
        self.assertEqual(self.client_for(self.superuser).get(detail_url).status_code, 200)
        self.assertEqual(self.client_for(self.regular2).get(detail_url).status_code, 200)

        own_url = f"/api/v1/applications/{self.app1.pk}/"
        self.assertEqual(self.client_for(self.regular).get(own_url).status_code, 200)
        self.assertEqual(self.client_for(self.organizer).get(own_url).status_code, 200)
        self.assertEqual(self.client_for(self.assignee).get(own_url).status_code, 403)
        self.assertEqual(
            self.client_for(self.regular).get("/api/v1/applications/999999/").status_code,
            404,
        )


class NotificationTests(WorkflowTestBase):
    def setUp(self):
        self.n1 = Notification.objects.create(
            user=self.regular,
            kind=Notification.Kind.STATUS_CHANGED,
            title="Первое",
            message="Сообщение 1",
        )
        self.n2 = Notification.objects.create(
            user=self.regular,
            kind=Notification.Kind.ASSIGNED,
            title="Второе",
            message="Сообщение 2",
        )
        self.foreign = Notification.objects.create(
            user=self.outsider,
            kind=Notification.Kind.STATUS_CHANGED,
            title="Чужое",
            message="Чужое сообщение",
        )

    def test_list_only_own_and_filter_unread(self):
        client = self.client_for(self.regular)
        response = client.get("/api/v1/notifications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            {item["id"] for item in response.data["results"]},
            {self.n1.pk, self.n2.pk},
        )
        ids = {item["id"] for item in response.data["results"]}
        self.assertNotIn(self.foreign.pk, ids)

        response = client.get("/api/v1/notifications/", {"unread": "true"})
        self.assertEqual(response.data["count"], 2)
        invalid = client.get("/api/v1/notifications/", {"unread": "perhaps"})
        self.assertEqual(invalid.status_code, 422)
        self.assertIn("unread", invalid.data["errors"])

    def test_mark_read_idempotent_and_foreign_returns_404(self):
        client = self.client_for(self.regular)
        response = client.post(f"/api/v1/notifications/{self.n1.pk}/read/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_read"])
        read_at = response.data["read_at"]
        self.assertIsNotNone(read_at)

        again = client.post(f"/api/v1/notifications/{self.n1.pk}/read/")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.data["read_at"], read_at)

        unread = client.get("/api/v1/notifications/", {"unread": "true"})
        self.assertEqual([item["id"] for item in unread.data["results"]], [self.n2.pk])

        foreign = client.post(f"/api/v1/notifications/{self.foreign.pk}/read/")
        self.assertEqual(foreign.status_code, 404)
        self.foreign.refresh_from_db()
        self.assertFalse(self.foreign.is_read)

    def test_read_all_updates_only_current_user(self):
        client = self.client_for(self.regular)
        response = client.post("/api/v1/notifications/read-all/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["updated"], 2)
        self.assertFalse(Notification.objects.filter(user=self.regular, is_read=False).exists())
        self.foreign.refresh_from_db()
        self.assertFalse(self.foreign.is_read)

        second = client.post("/api/v1/notifications/read-all/")
        self.assertEqual(second.data["updated"], 0)


class ReportTests(WorkflowTestBase):
    def setUp(self):
        self.app_pending = submit_application(self.regular, self.event, "Pending")
        self.app_approved = approve_application(
            submit_application(self.regular2, self.event2, "Approved").pk,
            self.organizer2,
            self.assignee.pk,
            "OK",
        )
        rejected = submit_application(self.outsider, self.event, "Rejected")
        self.app_rejected = reject_application(rejected.pk, self.organizer, "Причина")
        cancelled = submit_application(self.outsider, self.event2, "Cancelled")
        self.app_cancelled = cancel_application(cancelled.pk, self.outsider)

    def test_permissions_for_roles(self):
        self.assertEqual(
            self.client_for(self.regular).get("/api/v1/reports/applications/").status_code,
            403,
        )
        self.assertEqual(
            self.client_for(self.regular).get("/api/v1/reports/applications/export/").status_code,
            403,
        )
        self.assertEqual(
            self.client_for(self.organizer).get("/api/v1/reports/applications/").status_code,
            200,
        )
        self.assertEqual(
            self.client_for(self.superuser).get("/api/v1/reports/applications/").status_code,
            200,
        )

    def test_pro_user_sees_only_own_events_and_super_user_sees_all(self):
        organizer_response = self.client_for(self.organizer).get("/api/v1/reports/applications/")
        self.assertEqual(organizer_response.status_code, 200)
        data = organizer_response.data
        self.assertEqual(data["totals"]["total"], 2)
        self.assertEqual(data["totals"]["pending"], 1)
        self.assertEqual(data["totals"]["approved"], 0)
        self.assertEqual(data["totals"]["rejected"], 1)
        self.assertEqual(data["totals"]["cancelled"], 0)
        self.assertEqual(len(data["by_event"]), 1)
        self.assertEqual(data["by_event"][0]["event"]["id"], self.event.pk)
        self.assertEqual(data["by_assignee"], [])
        today = timezone.localdate()
        self.assertEqual(data["period"]["date_from"], today.replace(day=1).isoformat())
        self.assertEqual(data["period"]["date_to"], today.isoformat())

        organizer2_response = self.client_for(self.organizer2).get("/api/v1/reports/applications/")
        data2 = organizer2_response.data
        self.assertEqual(data2["totals"]["total"], 2)
        self.assertEqual(data2["totals"]["approved"], 1)
        self.assertEqual(data2["totals"]["cancelled"], 1)
        self.assertEqual(len(data2["by_event"]), 1)
        self.assertEqual(data2["by_event"][0]["event"]["id"], self.event2.pk)
        self.assertEqual(len(data2["by_assignee"]), 1)
        self.assertEqual(data2["by_assignee"][0]["assignee"]["id"], self.assignee.pk)
        self.assertEqual(data2["by_assignee"][0]["total"], 1)
        self.assertEqual(data2["by_assignee"][0]["approved"], 1)

        super_response = self.client_for(self.superuser).get("/api/v1/reports/applications/")
        super_data = super_response.data
        self.assertEqual(super_data["totals"]["total"], 4)
        self.assertEqual(super_data["totals"]["pending"], 1)
        self.assertEqual(super_data["totals"]["approved"], 1)
        self.assertEqual(super_data["totals"]["rejected"], 1)
        self.assertEqual(super_data["totals"]["cancelled"], 1)
        self.assertEqual(len(super_data["by_event"]), 2)
        self.assertEqual(len(super_data["by_assignee"]), 1)

    def test_report_filters_and_period(self):
        super_client = self.client_for(self.superuser)
        base = "/api/v1/reports/applications/"
        response = super_client.get(base, {"status": "approved"})
        self.assertEqual(response.data["totals"]["total"], 1)
        self.assertEqual(response.data["totals"]["approved"], 1)
        self.assertEqual(response.data["filters"]["status"], "approved")

        response = super_client.get(base, {"event": self.event.pk})
        self.assertEqual(response.data["totals"]["total"], 2)
        self.assertEqual(response.data["filters"]["event"], self.event.pk)

        response = super_client.get(base, {"event": self.event2.pk, "status": "cancelled"})
        self.assertEqual(response.data["totals"]["total"], 1)
        self.assertEqual(response.data["totals"]["cancelled"], 1)

        old_date = timezone.make_aware(datetime(2020, 1, 15, 12, 0))
        ParticipationApplication.objects.filter(pk=self.app_approved.pk).update(created_at=old_date)
        response = super_client.get(base, {"date_from": "2020-01-01", "date_to": "2020-01-31"})
        self.assertEqual(response.data["totals"]["total"], 1)
        self.assertEqual(response.data["totals"]["approved"], 1)
        self.assertEqual(
            response.data["period"],
            {"date_from": "2020-01-01", "date_to": "2020-01-31"},
        )

        response = self.client_for(self.organizer2).get(
            base, {"date_from": "2020-01-01", "date_to": "2020-01-31"}
        )
        self.assertEqual(response.data["totals"]["total"], 1)
        response = self.client_for(self.organizer).get(
            base, {"date_from": "2020-01-01", "date_to": "2020-01-31"}
        )
        self.assertEqual(response.data["totals"]["total"], 0)

    def test_report_parameter_validation(self):
        client = self.client_for(self.superuser)
        base = "/api/v1/reports/applications/"
        invalid_cases = [
            ({"date_from": "not-a-date"}, "date_from"),
            ({"date_to": "2026-13-40"}, "date_to"),
            ({"date_from": "2026-12-10", "date_to": "2026-12-01"}, "date_to"),
            ({"event": "abc"}, "event"),
            ({"event": 0}, "event"),
            ({"status": "unknown"}, "status"),
        ]
        for params, field in invalid_cases:
            with self.subTest(params=params):
                response = client.get(base, params)
                self.assertEqual(response.status_code, 422)
                self.assertIn("application/problem+json", response["Content-Type"])
                self.assertIn(field, response.data["errors"])

    def test_csv_export_content_and_filters(self):
        client = self.client_for(self.superuser)
        response = client.get("/api/v1/reports/applications/export/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("applications_report_", response["Content-Disposition"])
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8"))))
        self.assertEqual(
            rows[0],
            [
                "id",
                "event",
                "applicant",
                "status",
                "assignee",
                "created_at",
                "decided_at",
                "comment",
            ],
        )
        self.assertEqual(len(rows), 5)
        by_id = {int(row[0]): row for row in rows[1:]}
        self.assertEqual(by_id[self.app_approved.pk][2], "regular2")
        self.assertEqual(by_id[self.app_approved.pk][3], "approved")
        self.assertEqual(by_id[self.app_approved.pk][4], "assignee")
        self.assertEqual(by_id[self.app_rejected.pk][7], "Причина")

        filtered = client.get("/api/v1/reports/applications/export/", {"status": "approved"})
        filtered_rows = list(csv.reader(io.StringIO(filtered.content.decode("utf-8"))))
        self.assertEqual(len(filtered_rows), 2)
        self.assertEqual(int(filtered_rows[1][0]), self.app_approved.pk)

        organizer_rows = list(
            csv.reader(
                io.StringIO(
                    self.client_for(self.organizer)
                    .get("/api/v1/reports/applications/export/")
                    .content.decode("utf-8")
                )
            )
        )
        self.assertEqual(len(organizer_rows), 3)
        self.assertTrue(all(row[1] == "Event One" for row in organizer_rows[1:]))

        browser_accept = client.get(
            "/api/v1/reports/applications/export/",
            {"status": "approved"},
            HTTP_ACCEPT="text/csv, application/problem+json",
        )
        self.assertEqual(browser_accept.status_code, 200)
        self.assertIn("text/csv", browser_accept["Content-Type"])
        self.assertEqual(
            len(list(csv.reader(io.StringIO(browser_accept.content.decode("utf-8"))))),
            2,
        )
        browser_error = client.get(
            "/api/v1/reports/applications/export/",
            {"date_from": "bad"},
            HTTP_ACCEPT="text/csv, application/problem+json",
        )
        self.assertEqual(browser_error.status_code, 422)
        self.assertIn("application/problem+json", browser_error["Content-Type"])

        invalid = client.get("/api/v1/reports/applications/export/", {"date_from": "bad"})
        self.assertEqual(invalid.status_code, 422)
        self.assertIn("application/problem+json", invalid["Content-Type"])


class WebhookTests(WorkflowTestBase):
    def test_crud_permissions_and_validation(self):
        regular_client = self.client_for(self.regular)
        self.assertEqual(regular_client.get("/api/v1/webhooks/").status_code, 403)
        self.assertEqual(
            regular_client.post(
                "/api/v1/webhooks/",
                {"url": "https://example.test/hook"},
                format="json",
            ).status_code,
            403,
        )

        owner_client = self.client_for(self.organizer)
        response = owner_client.post(
            "/api/v1/webhooks/",
            {
                "url": "https://example.test/hook",
                "description": "Integration",
                "events": ["application.approved"],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        data = response.data
        self.assertEqual(len(data["secret"]), 64)
        int(data["secret"], 16)
        self.assertTrue(data["is_active"])
        self.assertEqual(data["events"], ["application.approved"])
        self.assertIn("/api/v1/webhooks/", response["Location"])
        endpoint = WebhookEndpoint.objects.get(pk=data["id"])
        self.assertEqual(endpoint.owner_id, self.organizer.pk)

        defaults = owner_client.post(
            "/api/v1/webhooks/", {"url": "http://example.test/all"}, format="json"
        )
        self.assertEqual(defaults.status_code, 201)
        self.assertEqual(defaults.data["events"], [])

        for payload, field in [
            ({"url": "ftp://example.test/hook"}, "url"),
            ({"url": "not-a-url"}, "url"),
            ({"url": "https://example.test/hook", "events": ["application.unknown"]}, "events"),
            (
                {
                    "url": "https://example.test/hook",
                    "events": ["application.approved", "application.approved"],
                },
                "events",
            ),
            ({}, "url"),
        ]:
            with self.subTest(payload=payload):
                bad = owner_client.post("/api/v1/webhooks/", payload, format="json")
                self.assertEqual(bad.status_code, 422)
                self.assertIn(field, bad.data["errors"])

        other_client = self.client_for(self.organizer2)
        self.assertEqual(other_client.get(f"/api/v1/webhooks/{endpoint.pk}/").status_code, 404)
        self.assertEqual(
            other_client.patch(
                f"/api/v1/webhooks/{endpoint.pk}/", {"is_active": False}, format="json"
            ).status_code,
            404,
        )
        self.assertEqual(other_client.delete(f"/api/v1/webhooks/{endpoint.pk}/").status_code, 404)
        other_list = other_client.get("/api/v1/webhooks/")
        self.assertEqual(other_list.data["count"], 0)

        patched = owner_client.patch(
            f"/api/v1/webhooks/{endpoint.pk}/",
            {
                "url": "https://example.test/updated",
                "description": "Updated",
                "events": ["application.rejected"],
                "is_active": False,
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["url"], "https://example.test/updated")
        self.assertEqual(patched.data["events"], ["application.rejected"])
        self.assertFalse(patched.data["is_active"])
        self.assertEqual(patched.data["secret"], data["secret"])

        deleted = owner_client.delete(f"/api/v1/webhooks/{endpoint.pk}/")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(owner_client.get(f"/api/v1/webhooks/{endpoint.pk}/").status_code, 404)

    def test_event_filtering(self):
        only_approved = self.create_webhook(
            owner=self.organizer,
            url="http://example.test/approved",
            events=["application.approved"],
        )
        all_events = self.create_webhook(
            owner=self.organizer, url="http://example.test/all", events=[]
        )

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            created = self.client_for(self.regular).post(
                "/api/v1/applications/", {"event": self.event.pk}, format="json"
            )

        self.assertEqual(created.status_code, 201)
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=only_approved).count(), 0)
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=all_events).count(), 1)
        self.assertEqual(mocked_urlopen.call_count, 1)

        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", return_value=FakeResponse(204)
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            approved = self.client_for(self.organizer).post(
                f"/api/v1/applications/{created.data['id']}/approve/",
                {"assignee": self.assignee.pk},
                format="json",
            )

        self.assertEqual(approved.status_code, 200)
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=only_approved).count(), 1)
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=all_events).count(), 2)
        self.assertEqual(mocked_urlopen.call_count, 2)

    def test_delivery_failures_are_logged_and_do_not_break_operation(self):
        endpoint = self.create_webhook(owner=self.organizer, url="http://example.test/down")
        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen",
                side_effect=URLError("connection refused"),
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/", {"event": self.event.pk}, format="json"
            )

        self.assertEqual(response.status_code, 201)
        mocked_urlopen.assert_called_once()
        delivery = WebhookDelivery.objects.get(endpoint=endpoint)
        self.assertFalse(delivery.success)
        self.assertIsNone(delivery.response_status)
        self.assertIn("connection refused", delivery.error)
        self.assertIsNotNone(delivery.delivered_at)
        self.assertTrue(
            Notification.objects.filter(
                user=self.organizer, kind=Notification.Kind.APPLICATION_CREATED
            ).exists()
        )
        self.assertEqual(ParticipationApplication.objects.count(), 1)

        other_event = Event.objects.create(
            title_event="HTTP error event",
            description_Event="desc",
            event_place="Hall",
            event_date=date(2030, 10, 1),
            event_time=time(12, 0),
        )
        http_error = HTTPError("http://example.test/down", 500, "Server Error", {}, None)
        with (
            mock.patch(
                "module7.workflow.webhooks.urlopen", side_effect=http_error
            ) as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/",
                {"event": other_event.pk},
                format="json",
            )
        self.assertEqual(response.status_code, 201)
        delivery = WebhookDelivery.objects.exclude(pk=delivery.pk).get(endpoint=endpoint)
        self.assertFalse(delivery.success)
        self.assertEqual(delivery.response_status, 500)
        self.assertIn("500", delivery.error)
        mocked_urlopen.assert_called_once()

    @override_settings(MODULE7_WEBHOOKS_ENABLED=False)
    def test_webhooks_can_be_disabled_by_setting(self):
        endpoint = self.create_webhook(owner=self.organizer)
        with (
            mock.patch("module7.workflow.webhooks.urlopen") as mocked_urlopen,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client_for(self.regular).post(
                "/api/v1/applications/", {"event": self.event.pk}, format="json"
            )
        self.assertEqual(response.status_code, 201)
        mocked_urlopen.assert_not_called()
        self.assertEqual(WebhookDelivery.objects.filter(endpoint=endpoint).count(), 0)
        self.assertEqual(Notification.objects.filter(user=self.organizer).count(), 1)


class DatabaseConstraintTests(WorkflowTestBase):
    def test_approved_application_requires_assignee_and_decision_time(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ParticipationApplication.objects.create(
                event=self.event,
                applicant=self.regular,
                status="approved",
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ParticipationApplication.objects.create(
                event=self.event,
                applicant=self.regular,
                status="approved",
                assignee=self.assignee,
            )

    def test_invalid_status_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ParticipationApplication.objects.create(
                event=self.event,
                applicant=self.regular,
                status="unknown",
            )

    def test_partial_unique_active_application_constraint(self):
        first = ParticipationApplication.objects.create(
            event=self.event, applicant=self.regular, status="pending"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ParticipationApplication.objects.create(
                event=self.event,
                applicant=self.regular,
                status="approved",
                assignee=self.assignee,
                decided_at=timezone.now(),
            )

        first.status = "rejected"
        first.save(update_fields=["status"])
        second = ParticipationApplication.objects.create(
            event=self.event, applicant=self.regular, status="pending"
        )
        self.assertNotEqual(first.pk, second.pk)


class SessionAndInterfaceTests(WorkflowTestBase):
    def test_workflow_page_requires_login_and_renders_shell(self):
        anonymous = Client()
        response = anonymous.get("/workflow/events/1")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/users/login/", response["Location"])
        self.assertIn("next=", response["Location"])

        browser = Client()
        browser.force_login(self.regular)
        response = browser.get("/workflow/events/1")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "workflow/index.html")
        html = response.content.decode("utf-8")
        self.assertIn("workflow-user", html)
        self.assertIn("workflow/js/app.js", html)
        self.assertIn("workflow/css/app.css", html)
        self.assertIn("csrf-token", html)
        self.assertIn("route-announcer", html)
        self.assertIn("workflow/css/app.css", html)

    @override_settings(MODULE7_UI_ENABLED=False)
    def test_workflow_page_can_be_disabled(self):
        browser = Client()
        browser.force_login(self.regular)
        response = browser.get("/workflow/")
        self.assertEqual(response.status_code, 404)

    def test_session_authentication_requires_csrf_for_mutations(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.regular)
        page = browser.get("/workflow/")
        self.assertEqual(page.status_code, 200)
        token = browser.cookies["csrftoken"].value
        self.assertTrue(token)

        before = ParticipationApplication.objects.count()
        forbidden = browser.post(
            "/api/v1/applications/",
            data=json.dumps({"event": self.event.pk}),
            content_type="application/json",
        )
        self.assertEqual(forbidden.status_code, 403)
        self.assertIn("application/problem+json", forbidden["Content-Type"])
        self.assertEqual(ParticipationApplication.objects.count(), before)

        allowed = browser.post(
            "/api/v1/applications/",
            data=json.dumps({"event": self.event.pk}),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(allowed.status_code, 201)
        self.assertEqual(ParticipationApplication.objects.count(), before + 1)

        read = browser.get("/api/v1/notifications/")
        self.assertEqual(read.status_code, 200)

    @override_settings(API_KEY="test-api-key", API_KEY_USERNAME="organizer")
    def test_api_key_still_works_for_new_resources(self):
        client = APIClient()
        client.credentials(HTTP_X_API_KEY="test-api-key")
        response = client.get("/api/v1/applications/")
        self.assertEqual(response.status_code, 200)
        response = client.get("/api/v1/reports/applications/")
        self.assertEqual(response.status_code, 200)
        response = client.get("/api/v1/webhooks/")
        self.assertEqual(response.status_code, 200)

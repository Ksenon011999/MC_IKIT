from datetime import date, time
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from backend.add_event.forms import UserAnswerForm
from backend.add_event.models import Event, EventRating, ExtraInfo, UserAnswer

User = get_user_model()


class UserAnswerFormTeamSizeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.captain = User.objects.create_user(
            username="captain",
            Name_User="Captain",
            VK_id="",
            Number_of_group="",
        )
        cls.member = User.objects.create_user(
            username="member",
            Name_User="Member",
            VK_id="",
            Number_of_group="",
        )
        cls.event = Event.objects.create(
            title_event="Team event",
            description_Event="Team event description",
            event_place="Hall",
            event_date=date(2027, 1, 1),
            event_time=time(12, 0),
        )

    def build_form(self, min_team_size, max_team_size=5, data=None):
        extra_info = ExtraInfo.objects.create(
            event=self.event,
            question="Team",
            field_type="team",
            min_team_size=min_team_size,
            max_team_size=max_team_size,
        )
        form = UserAnswerForm(
            data=data or {},
            extra_infos=[extra_info],
            user=self.captain,
        )
        return form, extra_info

    def test_captain_alone_is_rejected_when_minimum_is_two(self):
        form, _ = self.build_form(min_team_size=2)

        self.assertFalse(form.is_valid())
        self.assertIn(
            "В команде должно быть не менее 2 участников (включая капитана)",
            form.errors["__all__"],
        )

    def test_captain_alone_is_allowed_when_minimum_is_one(self):
        form, _ = self.build_form(min_team_size=1)

        self.assertTrue(form.is_valid(), form.errors)

    def test_captain_with_one_member_meets_minimum_of_two(self):
        extra_info = ExtraInfo.objects.create(
            event=self.event,
            question="Team",
            field_type="team",
            min_team_size=2,
            max_team_size=5,
        )
        form = UserAnswerForm(
            data={f"team_members_{extra_info.pk}": [str(self.member.pk)]},
            extra_infos=[extra_info],
            user=self.captain,
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_registration_endpoint_rejects_captain_alone(self):
        extra_info = ExtraInfo.objects.create(
            event=self.event,
            question="Team",
            field_type="team",
            min_team_size=2,
            max_team_size=5,
        )
        self.client.force_login(self.captain)

        # Интерфейс отправляет название команды, но участники не выбраны.
        response = self.client.post(
            reverse("add_events:event_register", args=[self.event.pk]),
            {f"team_name_{extra_info.pk}": "Solo team"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("не менее 2", response.json()["errors"]["__all__"][0])
        self.assertFalse(self.event.users_members.filter(pk=self.captain.pk).exists())
        self.assertFalse(UserAnswer.objects.filter(extra_info=extra_info).exists())


class DatabaseConstraintTests(TestCase):
    """Правила, которые должны действовать на уровне схемы БД."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="db_user",
            Name_User="DB User",
            VK_id="",
            Number_of_group="",
        )
        cls.other_user = User.objects.create_user(
            username="db_other_user",
            Name_User="DB Other User",
            VK_id="",
            Number_of_group="",
        )
        cls.event = Event.objects.create(
            title_event="Constraint event",
            description_Event="Constraint event description",
            event_place="Hall",
            event_date=date(2027, 2, 1),
            event_time=time(12, 0),
        )

    def test_rating_zero_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EventRating.objects.create(user=self.user, event=self.event, rating=0)

    def test_rating_six_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            EventRating.objects.create(user=self.user, event=self.event, rating=6)

    def test_rating_boundaries_are_accepted(self):
        EventRating.objects.create(user=self.user, event=self.event, rating=1)
        EventRating.objects.create(user=self.other_user, event=self.event, rating=5)

        self.assertEqual(EventRating.objects.filter(event=self.event).count(), 2)

    def test_team_size_min_greater_than_max_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ExtraInfo.objects.create(
                event=self.event,
                field_type="team",
                min_team_size=5,
                max_team_size=2,
            )

    def test_team_size_min_equal_to_max_is_accepted(self):
        extra_info = ExtraInfo.objects.create(
            event=self.event,
            field_type="team",
            min_team_size=2,
            max_team_size=2,
        )

        self.assertEqual(extra_info.min_team_size, 2)

    def test_zero_team_size_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ExtraInfo.objects.create(
                event=self.event,
                field_type="team",
                min_team_size=0,
                max_team_size=5,
            )


class RegistrationTransactionTests(TransactionTestCase):
    """Проверки свободных мест должны повторяться под блокировкой."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="racer",
            Name_User="Racer",
            VK_id="",
            Number_of_group="",
        )
        self.event = Event.objects.create(
            title_event="Last slot event",
            description_Event="Last slot event description",
            event_place="Hall",
            event_date=date(2027, 3, 1),
            event_time=time(12, 0),
            max_members=1,
        )

    def test_free_slot_check_repeats_inside_transaction(self):
        self.client.force_login(self.user)
        checks = []
        original = Event.has_free_slots

        def spy(event, count=1):
            checks.append(transaction.get_connection().in_atomic_block)
            return original(event, count)

        with mock.patch.object(Event, "has_free_slots", spy):
            response = self.client.post(reverse("add_events:event_register", args=[self.event.pk]))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(checks[0], "быстрая проверка должна идти до транзакции")
        self.assertTrue(checks[-1], "окончательная проверка должна идти в транзакции")
        self.assertTrue(self.event.users_members.filter(pk=self.user.pk).exists())

    def test_slot_taken_after_early_check_is_rejected(self):
        self.client.force_login(self.user)
        calls = 0

        def racing_check(event, count=1):
            nonlocal calls
            calls += 1
            # Место свободно на быстрой проверке и уже занято к моменту записи.
            return calls == 1

        with mock.patch.object(Event, "has_free_slots", racing_check):
            response = self.client.post(reverse("add_events:event_register", args=[self.event.pk]))

        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.event.users_members.filter(pk=self.user.pk).exists())

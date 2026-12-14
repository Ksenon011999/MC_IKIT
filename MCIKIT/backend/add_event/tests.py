from datetime import date, time

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from backend.add_event.forms import UserAnswerForm
from backend.add_event.models import Event, ExtraInfo, UserAnswer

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

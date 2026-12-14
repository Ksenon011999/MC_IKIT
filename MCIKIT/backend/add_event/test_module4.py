from django.test import SimpleTestCase
from .forms import ExtraInfoForm


class TeamLimitsTests(SimpleTestCase):
    def form(self, minimum, maximum):
        return ExtraInfoForm(data={
            'field_type': 'team', 'question': 'Team',
            'min_team_size': minimum, 'max_team_size': maximum,
        })

    def test_valid_limits(self):
        self.assertTrue(self.form(2, 5).is_valid())

    def test_equal_limits(self):
        self.assertTrue(self.form(1, 1).is_valid())

    def test_reversed_limits(self):
        self.assertFalse(self.form(5, 2).is_valid())

    def test_zero_minimum(self):
        self.assertFalse(self.form(0, 5).is_valid())

    def test_missing_maximum(self):
        self.assertFalse(self.form(2, '').is_valid())


from types import SimpleNamespace
from unittest.mock import patch
from .forms import UserAnswerForm


class TeamRegistrationTests(SimpleTestCase):
    def test_captain_alone_below_minimum(self):
        info = SimpleNamespace(id=1, field_type='team',
                               min_team_size=2, max_team_size=4)
        with patch('backend.add_event.forms.ExtraInfo.objects.get', return_value=info):
            form = UserAnswerForm(data={'team_name_1': 'Team'},
                                  extra_infos=[info])
            self.assertFalse(form.is_valid())

    def test_captain_alone_at_minimum(self):
        info = SimpleNamespace(id=1, field_type='team',
                               min_team_size=1, max_team_size=4)
        with patch('backend.add_event.forms.ExtraInfo.objects.get', return_value=info):
            form = UserAnswerForm(data={'team_name_1': 'Team'},
                                  extra_infos=[info])
            self.assertTrue(form.is_valid())

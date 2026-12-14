from django.test import SimpleTestCase
from .models import User


class UserRoleTests(SimpleTestCase):
    def test_regular_role(self):
        user = User(role='user')
        self.assertFalse(user.is_pro_user())
        self.assertFalse(user.is_super_user())

    def test_pro_role(self):
        user = User(role='pro_user')
        self.assertTrue(user.is_pro_user())
        self.assertFalse(user.is_super_user())

    def test_super_role(self):
        user = User(role='super_user')
        self.assertTrue(user.is_pro_user())
        self.assertTrue(user.is_super_user())

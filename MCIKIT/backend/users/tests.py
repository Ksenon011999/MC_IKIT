from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

User = get_user_model()


class UserRoleConstraintTests(TestCase):
    """Роль пользователя должна проверяться на уровне схемы БД."""

    def test_invalid_role_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(
                username="invalid_role",
                Name_User="Invalid Role",
                VK_id="",
                Number_of_group="",
                role="invalid",
            )

    def test_known_roles_are_accepted(self):
        for index, role in enumerate(["user", "pro_user", "super_user"]):
            with self.subTest(role=role):
                user = User.objects.create_user(
                    username=f"role_{index}",
                    Name_User=f"Role {index}",
                    VK_id="",
                    Number_of_group="",
                    role=role,
                )
                user.refresh_from_db()
                self.assertEqual(user.role, role)

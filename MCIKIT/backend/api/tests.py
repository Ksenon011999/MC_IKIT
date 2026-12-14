from datetime import date, time

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from backend.add_event.models import Event, EventRating, ExtraInfo
from backend.users.models import EventOrganizer

User = get_user_model()

API_KEY = "test-api-key"
SERVICE_USERNAME = "api-service"


@override_settings(API_KEY=API_KEY, API_KEY_USERNAME=SERVICE_USERNAME)
class APITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.service = User.objects.create_user(
            username=SERVICE_USERNAME,
            Name_User="API Service",
            Number_of_group="",
            role="super_user",
        )
        cls.organizer = User.objects.create_user(
            username="organizer",
            Name_User="Organizer",
            Number_of_group="IKIT-1",
            role="pro_user",
        )
        cls.regular = User.objects.create_user(
            username="regular",
            Name_User="Regular",
            Number_of_group="IKIT-2",
            role="user",
        )
        cls.outsider = User.objects.create_user(
            username="outsider",
            Name_User="Outsider",
            Number_of_group="IKIT-3",
            role="user",
        )
        cls.past_event = Event.objects.create(
            title_event="Past event",
            description_Event="Past event description",
            event_place="Hall 1",
            event_date=date(2020, 1, 1),
            event_time=time(12, 0),
            max_members=1,
        )
        cls.future_event = Event.objects.create(
            title_event="Future event",
            description_Event="Future event description",
            event_place="Hall 2",
            event_date=date(2030, 1, 1),
            event_time=time(12, 0),
            max_members=10,
        )
        EventOrganizer.objects.create(user=cls.service, event=cls.past_event, added_by=cls.service)
        EventOrganizer.objects.create(
            user=cls.service, event=cls.future_event, added_by=cls.service
        )

    def setUp(self):
        self.client = APIClient()
        self.client.credentials(HTTP_X_API_KEY=API_KEY)

    def test_missing_api_key_returns_401_problem(self):
        response = APIClient().get("/api/v1/events/")

        self.assertEqual(response.status_code, 401)
        self.assertIn("application/problem+json", response["Content-Type"])
        self.assertEqual(response.data["status"], 401)
        self.assertIn("type", response.data)
        self.assertIn("title", response.data)
        self.assertIn("detail", response.data)

    def test_invalid_api_key_returns_401_problem(self):
        client = APIClient()
        client.credentials(HTTP_X_API_KEY="wrong-key")

        response = client.get("/api/v1/events/")

        self.assertEqual(response.status_code, 401)
        self.assertIn("application/problem+json", response["Content-Type"])

    def test_event_list_filters_and_pagination(self):
        response = self.client.get("/api/v1/events/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("results", response.data)
        self.assertEqual(response.data["count"], 2)

        response = self.client.get("/api/v1/events/", {"search": "Future"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Future event")

        response = self.client.get("/api/v1/events/", {"date_from": "2025-01-01"})
        self.assertEqual(response.data["count"], 1)

        response = self.client.get("/api/v1/events/", {"date_from": "not-a-date"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("errors", response.data)

    def test_page_size_above_maximum_returns_422_problem(self):
        response = self.client.get("/api/v1/events/", {"page_size": 101})

        self.assertEqual(response.status_code, 422)
        self.assertIn("application/problem+json", response["Content-Type"])
        self.assertEqual(response.data["status"], 422)
        self.assertIn("page_size", response.data["errors"])

    def test_page_size_invalid_values_return_422(self):
        for page_size in (0, -1, "abc", "1.5", ""):
            with self.subTest(page_size=page_size):
                response = self.client.get("/api/v1/events/", {"page_size": page_size})

                self.assertEqual(response.status_code, 422)
                self.assertIn("page_size", response.data["errors"])

    def test_page_size_boundaries_are_accepted(self):
        response = self.client.get("/api/v1/events/", {"page_size": 100})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 2)

        response = self.client.get("/api/v1/events/", {"page_size": 1})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)

    def test_event_create_as_pro_user(self):
        response = self.client.post(
            "/api/v1/events/",
            {
                "title": "New event",
                "description": "New event description",
                "place": "Hall 3",
                "date": "2026-05-01",
                "time": "18:30:00",
                "max_members": 5,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["title"], "New event")
        self.assertEqual(response.data["registered_count"], 0)
        created = Event.objects.get(title_event="New event")
        self.assertTrue(created.is_user_organizer(self.service))

    def test_event_create_is_forbidden_for_regular_user(self):
        client = APIClient()
        client.force_authenticate(user=self.regular)

        response = client.post(
            "/api/v1/events/",
            {
                "title": "Forbidden event",
                "description": "Description",
                "place": "Hall",
                "date": "2026-05-01",
                "time": "18:30:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertIn("application/problem+json", response["Content-Type"])

    def test_event_update_and_delete_permissions(self):
        response = self.client.patch(
            f"/api/v1/events/{self.past_event.pk}/",
            {"title": "Updated title"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.past_event.refresh_from_db()
        self.assertEqual(self.past_event.title_event, "Updated title")

        regular_client = APIClient()
        regular_client.force_authenticate(user=self.regular)
        response = regular_client.patch(
            f"/api/v1/events/{self.past_event.pk}/",
            {"title": "Hacked title"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

        response = self.client.delete(f"/api/v1/events/{self.past_event.pk}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Event.objects.filter(pk=self.past_event.pk).exists())

    def test_event_validation_error_is_422_problem(self):
        response = self.client.post(
            "/api/v1/events/",
            {
                "description": "No title",
                "place": "Hall",
                "date": "2026-05-01",
                "time": "18:30:00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("application/problem+json", response["Content-Type"])
        self.assertEqual(response.data["status"], 422)
        self.assertIn("title", response.data["errors"])

    def test_review_create_duplicate_and_future_event(self):
        response = self.client.post(
            f"/api/v1/events/{self.past_event.pk}/reviews/",
            {"rating": 5, "likes": "Great", "dislikes": ""},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["rating"], 5)

        response = self.client.post(
            f"/api/v1/events/{self.past_event.pk}/reviews/",
            {"rating": 4},
            format="json",
        )
        self.assertEqual(response.status_code, 409)

        response = self.client.post(
            f"/api/v1/events/{self.future_event.pk}/reviews/",
            {"rating": 4},
            format="json",
        )
        self.assertEqual(response.status_code, 422)

        response = self.client.post(
            f"/api/v1/events/{self.past_event.pk}/reviews/",
            {"rating": 6},
            format="json",
        )
        self.assertEqual(response.status_code, 422)

    def test_review_update_and_delete_permissions(self):
        review = EventRating.objects.create(user=self.regular, event=self.past_event, rating=3)

        owner_client = APIClient()
        owner_client.force_authenticate(user=self.regular)
        response = owner_client.patch(f"/api/v1/reviews/{review.pk}/", {"rating": 4}, format="json")
        self.assertEqual(response.status_code, 200)

        outsider_client = APIClient()
        outsider_client.force_authenticate(user=self.outsider)
        response = outsider_client.delete(f"/api/v1/reviews/{review.pk}/")
        self.assertEqual(response.status_code, 403)

        response = self.client.delete(f"/api/v1/reviews/{review.pk}/")
        self.assertEqual(response.status_code, 204)

    def test_registration_flow(self):
        response = self.client.post(
            f"/api/v1/events/{self.past_event.pk}/registrations/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(self.past_event.users_members.filter(pk=self.service.pk).exists())

        response = self.client.post(
            f"/api/v1/events/{self.past_event.pk}/registrations/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 409)

        response = self.client.get(f"/api/v1/events/{self.past_event.pk}/registrations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

        response = self.client.delete(
            f"/api/v1/events/{self.past_event.pk}/registrations/{self.service.pk}/"
        )
        self.assertEqual(response.status_code, 204)
        self.assertFalse(self.past_event.users_members.filter(pk=self.service.pk).exists())

    def test_put_registration_is_idempotent(self):
        url = f"/api/v1/events/{self.future_event.pk}/registrations/{self.service.pk}/"

        response = self.client.put(url, {}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertIn("Location", response)

        response = self.client.put(url, {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.future_event.users_members.filter(pk=self.service.pk).count(), 1)

        response = self.client.put(
            f"/api/v1/events/{self.future_event.pk}/registrations/{self.regular.pk}/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_registration_conflicts(self):
        full_event = Event.objects.create(
            title_event="Full event",
            description_Event="Description",
            event_place="Hall",
            event_date=date(2020, 2, 1),
            event_time=time(12, 0),
            max_members=1,
        )
        full_event.users_members.add(self.regular)

        response = self.client.post(
            f"/api/v1/events/{full_event.pk}/registrations/", {}, format="json"
        )
        self.assertEqual(response.status_code, 409)

        closed_event = Event.objects.create(
            title_event="Closed event",
            description_Event="Description",
            event_place="Hall",
            event_date=date(2020, 3, 1),
            event_time=time(12, 0),
            registration_closed=True,
        )
        response = self.client.post(
            f"/api/v1/events/{closed_event.pk}/registrations/", {}, format="json"
        )
        self.assertEqual(response.status_code, 409)

        questions_event = Event.objects.create(
            title_event="Questions event",
            description_Event="Description",
            event_place="Hall",
            event_date=date(2020, 4, 1),
            event_time=time(12, 0),
        )
        ExtraInfo.objects.create(event=questions_event, question="Why?", field_type="text")
        response = self.client.post(
            f"/api/v1/events/{questions_event.pk}/registrations/", {}, format="json"
        )
        self.assertEqual(response.status_code, 422)

    def test_registration_list_is_organizer_only(self):
        regular_client = APIClient()
        regular_client.force_authenticate(user=self.regular)

        response = regular_client.get(f"/api/v1/events/{self.past_event.pk}/registrations/")

        self.assertEqual(response.status_code, 403)

    def test_users_list_filters_and_detail(self):
        response = self.client.get("/api/v1/users/")

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.data["count"], 4)

        response = self.client.get("/api/v1/users/", {"search": "Regular"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["username"], "regular")

        response = self.client.get("/api/v1/users/", {"role": "pro_user"})
        self.assertEqual(response.data["count"], 1)

        response = self.client.get("/api/v1/users/", {"role": "unknown"})
        self.assertEqual(response.status_code, 422)

        response = self.client.get(f"/api/v1/users/{self.regular.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], "regular")

    def test_method_and_media_type_errors(self):
        response = self.client.put("/api/v1/events/", {}, format="json")
        self.assertEqual(response.status_code, 405)
        self.assertIn("application/problem+json", response["Content-Type"])

        response = self.client.post("/api/v1/events/", data="plain text", content_type="text/plain")
        self.assertEqual(response.status_code, 415)

    def test_swagger_ui_and_openapi_schema_are_available(self):
        response = self.client.get("/api/docs/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SwaggerUIBundle")
        self.assertContains(response, "/api/schema/")

        response = self.client.get("/api/schema/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/yaml")
        self.assertIn(b"openapi: 3.0.3", b"".join(response.streaming_content))

    def test_malformed_json_returns_400_problem(self):
        response = self.client.post(
            "/api/v1/events/",
            data="{not-json",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("application/problem+json", response["Content-Type"])
        self.assertEqual(response.data["status"], 400)

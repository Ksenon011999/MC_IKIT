from django.test import SimpleTestCase


class HealthTests(SimpleTestCase):
    def test_get_health(self):
        response = self.client.get('/health')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_trailing_slash(self):
        self.assertEqual(self.client.get('/health/').status_code, 200)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post('/health').status_code, 405)

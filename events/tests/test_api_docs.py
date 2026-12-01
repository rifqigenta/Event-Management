from django.test import TestCase


class ApiDocsTests(TestCase):
    def test_schema_is_served(self):
        response = self.client.get("/api/schema/")
        self.assertEqual(response.status_code, 200)

    def test_schema_contains_main_paths(self):
        content = self.client.get("/api/schema/").content.decode()
        for path in ["/api/v1/events/", "/api/v1/sessions/", "/api/v1/registrations/"]:
            self.assertIn(path, content)

    def test_swagger_ui_is_served(self):
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
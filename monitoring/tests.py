from django.test import SimpleTestCase


class StartPageTests(SimpleTestCase):
    """ЛР15: базові HTTP-відповіді без бази даних."""

    def test_index_ok(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Варіант 5")

    def test_missing_route_404(self):
        self.assertEqual(self.client.get("/missing/").status_code, 404)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post("/").status_code, 405)

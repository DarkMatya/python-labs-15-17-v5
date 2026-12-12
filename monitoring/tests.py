from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Device
from .search import filter_by_name

# Пристрої варіанта 5 (вигадані) з profiles_15_18.json
VARIANT5 = [("Мережа стійка", "V05-A"), ("Мережа шафа", "V05-B"), ("Офіс", "V05-C")]


class DeviceTestCase(TestCase):
    def setUp(self):
        self.devices = [Device.objects.create(name=n, serial=s) for n, s in VARIANT5]

    def serials(self, response):
        return [d.serial for d in response.context["devices"]]


class PagesTests(DeviceTestCase):
    def test_index_lists_all(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "monitoring/index.html")
        self.assertEqual(self.serials(response), ["V05-A", "V05-B", "V05-C"])

    def test_detail(self):
        response = self.client.get(f"/devices/{self.devices[0].pk}/")
        self.assertContains(response, "Мережа стійка")
        self.assertContains(response, "V05-A")

    def test_missing_device_404(self):
        self.assertEqual(self.client.get("/devices/999/").status_code, 404)

    def test_wrong_type_404(self):
        self.assertEqual(self.client.get("/devices/abc/").status_code, 404)

    def test_post_405(self):
        self.assertEqual(self.client.post("/").status_code, 405)

    def test_empty_database(self):
        Device.objects.all().delete()
        self.assertContains(self.client.get("/"), "Пристроїв немає")

    def test_html_escaped(self):
        self.devices[2].name = "<b>Офіс</b>"
        self.devices[2].save()
        response = self.client.get("/")
        self.assertContains(response, "&lt;b&gt;Офіс&lt;/b&gt;")
        self.assertNotContains(response, "<b>Офіс</b>")


class SearchTests(DeviceTestCase):
    def test_variant_query(self):
        response = self.client.get("/", {"q": "Мережа"})
        self.assertEqual(self.serials(response), ["V05-A", "V05-B"])

    def test_lowercase_ukrainian(self):
        # SQLite icontains тут повернув би порожній список
        self.assertEqual(self.serials(self.client.get("/", {"q": "мережа"})), ["V05-A", "V05-B"])

    def test_part_of_word_and_spaces(self):
        self.assertEqual(self.serials(self.client.get("/", {"q": "  шаф  "})), ["V05-B"])

    def test_empty_parameter_shows_all(self):
        self.assertEqual(len(self.serials(self.client.get("/", {"q": ""}))), 3)
        self.assertEqual(len(self.serials(self.client.get("/?q="))), 3)

    def test_no_match(self):
        response = self.client.get("/", {"q": "неіснуючий-зразок"})
        self.assertEqual(self.serials(response), [])
        self.assertContains(response, "Пристроїв немає")

    def test_search_does_not_change_db(self):
        before = list(Device.objects.values())
        self.client.get("/", {"q": "Мережа"})
        self.assertEqual(list(Device.objects.values()), before)

    def test_filter_function(self):
        self.assertEqual([d.serial for d in filter_by_name(Device.objects.all(), "ОФІС")], ["V05-C"])


class IntegrityAndAccessTests(DeviceTestCase):
    def test_unique_serial_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Device.objects.create(name="Дублікат", serial="V05-A")
        self.assertEqual(Device.objects.count(), 3)

    def test_anonymous_redirected_from_admin(self):
        response = self.client.get("/admin/monitoring/device/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])

    def test_ordinary_user_no_admin(self):
        self.client.force_login(get_user_model().objects.create_user("reader_v05"))
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_staff_without_permissions_403(self):
        user = get_user_model().objects.create_user("staff_v05", is_staff=True)
        self.client.force_login(user)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/monitoring/device/").status_code, 403)

    def test_superuser_admin_duplicate_form_error(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin_v05"))
        response = self.client.post("/admin/monitoring/device/add/",
                                    {"name": "Дублікат", "serial": "V05-A", "_save": "1"})
        self.assertEqual(response.status_code, 200)  # форма повернулась з помилкою
        self.assertContains(response, "вже існує")
        self.assertEqual(Device.objects.count(), 3)

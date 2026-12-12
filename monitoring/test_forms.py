"""ЛР18: захищена форма вимірювань, власники пристроїв і критерій якості.

Дані: навчальний профіль варіанта 5 (load_variant: V05-A, V05-B, V05-C,
10 вимірювань). Власників задано окремо в тестах, профіль JSON не змінено:
    student_a -> V05-A,   student_b -> V05-B,   V05-C - нічийний (owner=NULL).
Паролі не потрібні: force_login (пароль не перевіряється).
"""
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db.models import ProtectedError
from django.test import Client, TestCase
from django.utils import timezone

from .forms import MeasurementForm
from .models import Device, Measurement

URL = "/measurements/new/"


class OwnerDataMixin:
    @classmethod
    def setUpTestData(cls):
        call_command("load_variant", stdout=StringIO())
        User = get_user_model()
        cls.user_a = User.objects.create_user("student_a")
        cls.user_b = User.objects.create_user("student_b")
        cls.a = Device.objects.get(serial="V05-A")
        cls.b = Device.objects.get(serial="V05-B")
        cls.c = Device.objects.get(serial="V05-C")
        # Явна відповідність користувач -> serial (не «перший користувач»).
        call_command("assign_owner", "student_a", "V05-A", stdout=StringIO())
        call_command("assign_owner", "student_b", "V05-B", stdout=StringIO())

    def setUp(self):
        self.client.force_login(self.user_a)
        self.time = timezone.now() - timedelta(days=1)
        self.before = Measurement.objects.count()  # 10 з профілю

    def data(self, device=None, temperature="30.50", measured_at=None, **extra):
        return {"device": (device or self.a).pk, "temperature": temperature,
                "measured_at": (measured_at or self.time).isoformat(), **extra}

    def assertNoInsert(self):
        self.assertEqual(Measurement.objects.count(), self.before)

    def assertDeviceRejected(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIn("device", response.context["form"].errors)
        self.assertNoInsert()


class OwnershipTests(OwnerDataMixin, TestCase):
    def test_owners_assigned_explicitly(self):
        owners = dict(Device.objects.values_list("serial", "owner__username"))
        self.assertEqual(owners, {"V05-A": "student_a", "V05-B": "student_b", "V05-C": None})
        self.assertEqual(self.before, 10)

    def test_get_lists_only_own_devices(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["form"].fields["device"].queryset), [self.a])
        self.assertContains(response, "V05-A")
        self.assertNotContains(response, "V05-B")
        self.assertNoInsert()

    def test_own_post_creates_one_record(self):
        response = self.client.post(URL, self.data())
        self.assertRedirects(response, f"/devices/{self.a.pk}/")
        self.assertEqual(Measurement.objects.count(), self.before + 1)
        latest = Measurement.objects.filter(device=self.a).first()
        self.assertEqual(latest.temperature, Decimal("30.50"))

    def test_foreign_device_rejected(self):
        self.assertDeviceRejected(self.client.post(URL, self.data(device=self.b)))

    def test_unowned_device_rejected(self):
        self.assertDeviceRejected(self.client.post(URL, self.data(device=self.c)))

    def test_missing_device_id_rejected(self):
        data = self.data()
        data["device"] = 999
        self.assertDeviceRejected(self.client.post(URL, data))

    def test_hidden_owner_fields_ignored(self):
        # Підроблені owner/user_id у POST не дають доступу до чужого пристрою.
        forged = self.data(device=self.b, owner=self.user_a.pk, user_id=self.user_b.pk)
        self.assertDeviceRejected(self.client.post(URL, forged))
        self.b.refresh_from_db()
        self.assertEqual(self.b.owner, self.user_b)

    def test_staff_does_not_bypass_owner(self):
        staff = get_user_model().objects.create_user("staff_c", is_staff=True, is_superuser=True)
        self.client.force_login(staff)
        self.assertDeviceRejected(self.client.post(URL, self.data()))

    def test_user_without_devices(self):
        nobody = get_user_model().objects.create_user("student_n")
        self.client.force_login(nobody)
        response = self.client.get(URL)
        self.assertContains(response, "Вам не призначено жодного пристрою")
        self.assertDeviceRejected(self.client.post(URL, self.data()))

    def test_second_user_own_post(self):
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.post(URL, self.data(device=self.b)).status_code, 302)
        self.assertEqual(Measurement.objects.count(), self.before + 1)
        before = Measurement.objects.count()
        response = self.client.post(URL, self.data(device=self.a))
        self.assertIn("device", response.context["form"].errors)
        self.assertEqual(Measurement.objects.count(), before)

    def test_form_requires_user(self):
        with self.assertRaises(TypeError):
            MeasurementForm()


class AccessAndCsrfTests(OwnerDataMixin, TestCase):
    def test_anonymous_get_redirects_to_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(URL), f"/admin/login/?next={URL}",
                             fetch_redirect_response=False)

    def test_anonymous_post_no_insert(self):
        self.client.logout()
        response = self.client.post(URL, self.data())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response["Location"].startswith("/admin/login/"))
        self.assertNoInsert()

    def test_csrf_missing_403(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user_a)
        self.assertEqual(client.post(URL, self.data()).status_code, 403)
        self.assertNoInsert()

    def test_csrf_valid_token_302(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user_a)
        page = client.get(URL)
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        token = client.cookies["csrftoken"].value
        response = client.post(URL, self.data(), HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Measurement.objects.count(), self.before + 1)

    def test_other_methods_405(self):
        self.assertEqual(self.client.put(URL, self.data()).status_code, 405)
        self.assertEqual(self.client.delete(URL).status_code, 405)
        self.assertNoInsert()

    def test_public_pages_stay_public(self):
        self.client.logout()
        self.assertEqual(self.client.get("/").status_code, 200)
        response = self.client.get(f"/devices/{self.c.pk}/")
        self.assertContains(response, "Власник: не призначено")


class InvalidDataTests(OwnerDataMixin, TestCase):
    def test_empty_post_is_bound_with_errors(self):
        response = self.client.post(URL, {})
        form = response.context["form"]
        self.assertEqual(response.status_code, 200)
        self.assertTrue(form.is_bound)
        self.assertEqual(set(form.errors), {"device", "temperature", "measured_at"})
        self.assertNoInsert()

    def test_out_of_range_rejected(self):
        for value in ("151", "150.01", "-80.01", "-100"):
            with self.subTest(value=value):
                response = self.client.post(URL, self.data(temperature=value))
                self.assertIn("temperature", response.context["form"].errors)
        self.assertNoInsert()

    def test_range_boundaries_accepted(self):
        for i, value in enumerate(("-80.00", "150.00")):
            with self.subTest(value=value):
                when = self.time - timedelta(minutes=i)
                response = self.client.post(URL, self.data(temperature=value, measured_at=when))
                self.assertEqual(response.status_code, 302)
        self.assertEqual(Measurement.objects.count(), self.before + 2)

    def test_not_a_number_rejected(self):
        for value in ("abc", "30,5", "1e3"):
            with self.subTest(value=value):
                response = self.client.post(URL, self.data(temperature=value))
                self.assertIn("temperature", response.context["form"].errors)
        self.assertNoInsert()

    def test_bad_datetime_rejected(self):
        response = self.client.post(URL, self.data() | {"measured_at": "32.13.2026"})
        self.assertIn("measured_at", response.context["form"].errors)
        self.assertNoInsert()

    def test_duplicate_device_time_rejected(self):
        # Перше вимірювання профілю: V05-A, 2026-10-05 08:00 UTC.
        existing = Measurement.objects.filter(device=self.a).order_by("measured_at").first()
        response = self.client.post(URL, self.data(measured_at=existing.measured_at))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertNoInsert()


class QualityCriterionTests(OwnerDataMixin, TestCase):
    """Інженерний критерій: час вимірювання не пізніше now + 5 хв."""

    def test_past_time_accepted(self):
        self.assertEqual(self.client.post(URL, self.data()).status_code, 302)
        self.assertEqual(Measurement.objects.count(), self.before + 1)

    def test_within_clock_skew_accepted(self):
        when = timezone.now() + timedelta(minutes=4)
        self.assertEqual(self.client.post(URL, self.data(measured_at=when)).status_code, 302)

    def test_beyond_clock_skew_rejected(self):
        when = timezone.now() + timedelta(minutes=6)
        response = self.client.post(URL, self.data(measured_at=when))
        self.assertEqual(response.context["form"].errors["measured_at"][0],
                         "Час вимірювання не може бути в майбутньому (допуск 5 хв).")
        self.assertNoInsert()

    def test_wrong_year_rejected(self):
        when = self.time.replace(year=2062)
        response = self.client.post(URL, self.data(measured_at=when))
        self.assertIn("measured_at", response.context["form"].errors)
        self.assertNoInsert()


class VariantThresholdViaFormTests(OwnerDataMixin, TestCase):
    """extra_criterion варіанта 5: перевищення лише temperature > 35."""

    def post_and_show(self, value):
        self.client.post(URL, self.data(temperature=value, measured_at=timezone.now()))
        return self.client.get(f"/devices/{self.a.pk}/").context["measurements"][0]

    def test_equal_threshold_is_normal(self):
        newest = self.post_and_show("35.00")
        self.assertEqual(newest.temperature, Decimal("35.00"))
        self.assertFalse(newest.is_over)

    def test_above_threshold_marked(self):
        newest = self.post_and_show("35.01")
        self.assertTrue(newest.is_over)
        response = self.client.get(f"/devices/{self.a.pk}/")
        self.assertContains(response, "перевищень (&gt; 35 °C): 2")


class OwnerModelTests(OwnerDataMixin, TestCase):
    def test_protect_user_with_devices(self):
        with self.assertRaises(ProtectedError):
            self.user_a.delete()
        self.assertTrue(get_user_model().objects.filter(username="student_a").exists())

    def test_unowned_devices_kept(self):
        self.assertEqual(Device.objects.count(), 3)
        self.assertEqual(list(Device.objects.filter(owner__isnull=True)
                              .values_list("serial", flat=True)), ["V05-C"])

    def test_assign_owner_refuses_other_owner(self):
        with self.assertRaisesMessage(CommandError, "уже має іншого власника"):
            call_command("assign_owner", "student_b", "V05-A", stdout=StringIO())
        self.a.refresh_from_db()
        self.assertEqual(self.a.owner, self.user_a)

    def test_assign_owner_unknown(self):
        with self.assertRaises(CommandError):
            call_command("assign_owner", "nobody", "V05-C", stdout=StringIO())
        with self.assertRaises(CommandError):
            call_command("assign_owner", "student_a", "NO-SUCH", stdout=StringIO())
        self.c.refresh_from_db()
        self.assertIsNone(self.c.owner)

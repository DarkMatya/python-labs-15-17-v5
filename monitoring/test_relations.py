"""ЛР17: зв'язки, CRUD, фільтри, агрегування, цілісність (дані варіанта 5)."""
from datetime import datetime, timezone
from decimal import Decimal
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Max, Q
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from .models import THRESHOLD, Device, Measurement, Passport, Tag


def at(hour, minute=0, day=5):
    return datetime(2026, 10, day, hour, minute, tzinfo=timezone.utc)


class Variant5Data(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("load_variant", stdout=StringIO())
        cls.a = Device.objects.get(serial="V05-A")
        cls.b = Device.objects.get(serial="V05-B")
        cls.c = Device.objects.get(serial="V05-C")


class LoadTests(Variant5Data):
    def test_counts(self):
        self.assertEqual((Device.objects.count(), Passport.objects.count(),
                          Tag.objects.count(), Measurement.objects.count()), (3, 2, 3, 10))

    def test_load_is_idempotent(self):
        call_command("load_variant", stdout=StringIO())
        self.assertEqual(Measurement.objects.count(), 10)
        self.assertEqual(Device.objects.count(), 3)


class RelationTests(Variant5Data):
    def test_one_to_one(self):
        self.assertEqual(self.a.passport.location, "Стійка А")
        self.assertEqual(Passport.objects.get(location="Шафа Б").device, self.b)
        self.assertFalse(hasattr(self.c, "passport"))

    def test_one_to_many(self):
        self.assertEqual(self.a.measurements.count(), 5)
        self.assertEqual(self.c.measurements.count(), 0)

    def test_many_to_many(self):
        self.assertEqual(sorted(self.a.tags.values_list("name", flat=True)), ["Вентиляція", "Мережеве"])
        self.assertEqual(sorted(Tag.objects.get(name="Мережеве").devices.values_list("serial", flat=True)),
                         ["V05-A", "V05-B"])

    def test_m2m_join_duplicates(self):
        qs = Device.objects.filter(tags__name__in=["Мережеве", "Вентиляція"])
        self.assertEqual((qs.count(), qs.distinct().count()), (3, 2))


class QueryTests(Variant5Data):
    def test_threshold_strict(self):
        over = Measurement.objects.filter(temperature__gt=THRESHOLD)
        self.assertEqual(sorted(over.values_list("temperature", flat=True)), [Decimal("36"), Decimal("37")])
        self.assertEqual(Measurement.objects.filter(temperature__gte=THRESHOLD).count(), 3)

    def test_aggregate_all(self):
        r = Measurement.objects.aggregate(mean=Avg("temperature"), top=Max("temperature"))
        self.assertEqual(r["mean"], Decimal("32.9"))
        self.assertEqual(r["top"], Decimal("37"))

    def test_annotate_per_device(self):
        rows = {d.serial: (d.n, d.mean, d.over) for d in Device.objects.annotate(
            n=Count("measurements"), mean=Avg("measurements__temperature"),
            over=Count("measurements", filter=Q(measurements__temperature__gt=THRESHOLD)))}
        self.assertEqual(rows["V05-A"], (5, Decimal("31.6"), 1))
        self.assertEqual(rows["V05-B"], (5, Decimal("34.2"), 1))
        self.assertEqual(rows["V05-C"], (0, None, 0))

    def test_annotate_single_query(self):
        with self.assertNumQueries(1):
            list(Device.objects.annotate(n=Count("measurements"), mean=Avg("measurements__temperature")))

    def test_without_measurements(self):
        self.assertEqual(list(Device.objects.filter(measurements__isnull=True)
                              .values_list("serial", flat=True)), ["V05-C"])

    def test_date_and_range(self):
        self.assertEqual(Measurement.objects.filter(measured_at__gte=at(9)).count(), 6)
        self.assertEqual(Measurement.objects.filter(temperature__range=(30, 33)).count(), 5)


class CrudTests(Variant5Data):
    def test_create_update_delete(self):
        m = Measurement.objects.create(device=self.c, temperature=Decimal("25.00"), measured_at=at(12))
        self.assertEqual(self.c.measurements.count(), 1)
        m.temperature = Decimal("26.50")
        m.save()
        m.refresh_from_db()
        self.assertEqual(m.temperature, Decimal("26.50"))
        m.delete()
        self.assertEqual(self.c.measurements.count(), 0)


class IntegrityTests(Variant5Data):
    def test_protect(self):
        with self.assertRaises(ProtectedError):
            self.a.delete()
        self.assertEqual((Device.objects.count(), Measurement.objects.count()), (3, 10))

    def test_cascade_passport_and_m2m(self):
        d = Device.objects.create(name="Тимчасовий", serial="V05-TMP")
        Passport.objects.create(device=d, location="Полиця")
        d.tags.add(Tag.objects.get(name="Резерв"))
        pk = d.pk
        d.delete()
        self.assertFalse(Passport.objects.filter(device_id=pk).exists())
        self.assertFalse(Device.tags.through.objects.filter(device_id=pk).exists())
        self.assertEqual(Tag.objects.count(), 3)  # самі мітки лишаються

    def test_model_validation(self):
        bad = Measurement(device=self.a, temperature=Decimal("151"), measured_at=at(12))
        with self.assertRaises(ValidationError) as ctx:
            bad.full_clean()
        self.assertIn("temperature", ctx.exception.message_dict)

    def test_boundaries_are_valid(self):
        for value in ("-80", "150"):
            Measurement(device=self.c, temperature=Decimal(value), measured_at=at(12)).full_clean()

    def test_db_check_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Measurement.objects.create(device=self.a, temperature=Decimal("-80.01"), measured_at=at(12))

    def test_db_unique_device_time(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Measurement.objects.create(device=self.a, temperature=Decimal("30"), measured_at=at(8))

    def test_second_passport_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Passport.objects.create(device=self.a, location="Другий")

    def test_admin_form_rejects_151(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin_v05"))
        response = self.client.post("/admin/monitoring/measurement/add/", {
            "device": self.a.pk, "temperature": "151", "measured_at_0": "06.10.2026",
            "measured_at_1": "10:00:00", "_save": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Measurement.objects.count(), 10)


class PageTests(Variant5Data):
    def test_index_aggregates(self):
        response = self.client.get("/")
        rows = {d.serial: d for d in response.context["devices"]}
        self.assertEqual((rows["V05-A"].n, rows["V05-A"].mean), (5, Decimal("31.6")))
        self.assertContains(response, "31,60")  # локалізація uk: кома
        self.assertContains(response, "немає даних")

    def test_detail_marks_over_threshold(self):
        response = self.client.get(f"/devices/{self.b.pk}/")
        self.assertContains(response, "перевищення", count=1)
        self.assertContains(response, "перевищень (&gt; 35 °C): 1")
        self.assertContains(response, "Шафа Б")

    def test_detail_without_measurements(self):
        response = self.client.get(f"/devices/{self.c.pk}/")
        self.assertContains(response, "Вимірювань немає")
        self.assertContains(response, "немає паспорта")
        self.assertContains(response, "Резерв")

    def test_orm_report_runs_and_rolls_back(self):
        out = StringIO()
        call_command("orm_report", stdout=out)
        self.assertIn("ProtectedError", out.getvalue())
        self.assertEqual(Measurement.objects.count(), 10)
        self.assertFalse(Device.objects.filter(serial="V05-TMP").exists())

"""Запити ORM ЛР17 з результатами (CRUD, фільтри, агрегування, цілісність).

    python manage.py load_variant
    python manage.py orm_report

Усі зміни (CRUD і негативні перевірки) виконуються всередині транзакції,
яка наприкінці відкочується, тому навчальна база лишається незмінною.
"""
from datetime import date, datetime, timezone
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, connection, transaction
from django.db.models import Avg, Count, Max, Min, Q
from django.db.models.deletion import ProtectedError
from django.test.utils import CaptureQueriesContext

from monitoring.models import THRESHOLD, Device, Measurement, Passport, Tag


class Rollback(Exception):
    pass


def fmt(value):
    if isinstance(value, Decimal):
        return format(value.quantize(Decimal("0.01")), "f")
    return "None" if value is None else str(value)


class Command(BaseCommand):
    help = "Показати результати запитів ORM варіанта 5."

    def out(self, label, value):
        self.stdout.write(f"{label}: {value}")

    def handle(self, *args, **options):
        if not Device.objects.filter(serial="V05-A").exists():
            raise CommandError("Спочатку виконайте: python manage.py load_variant")
        self.read_queries()
        try:
            with transaction.atomic():
                self.crud_and_integrity()
                raise Rollback
        except Rollback:
            pass
        self.out("Після відкату транзакції", self.counts())

    def counts(self):
        return (f"Device={Device.objects.count()} Passport={Passport.objects.count()} "
                f"Tag={Tag.objects.count()} Measurement={Measurement.objects.count()}")

    def read_queries(self):
        self.out("Початкові кількості", self.counts())
        a = Device.objects.get(serial="V05-A")
        # 1:1 у обидва боки
        self.out("1:1 V05-A.passport.location", a.passport.location)
        self.out("1:1 Passport('Шафа Б').device.serial",
                 Passport.objects.get(location="Шафа Б").device.serial)
        c = Device.objects.get(serial="V05-C")
        self.out("1:1 V05-C має паспорт", hasattr(c, "passport"))
        # 1:N
        self.out("1:N V05-A.measurements.count()", a.measurements.count())
        self.out("1:N V05-C.measurements.count()", c.measurements.count())
        # M:N у обидва боки
        self.out("M:N мітки V05-A", ", ".join(a.tags.values_list("name", flat=True)))
        self.out("M:N пристрої з міткою «Мережеве»",
                 list(Tag.objects.get(name="Мережеве").devices.values_list("serial", flat=True)))
        # Фільтри
        self.out(f"Фільтр temperature > {THRESHOLD}",
                 [(m.device.serial, fmt(m.temperature)) for m in
                  Measurement.objects.filter(temperature__gt=THRESHOLD)
                  .select_related("device").order_by("measured_at", "device__serial")])
        self.out(f"Фільтр temperature >= {THRESHOLD}",
                 Measurement.objects.filter(temperature__gte=THRESHOLD).count())
        self.out("Фільтр діапазону 30..33",
                 [fmt(v) for v in Measurement.objects.filter(temperature__range=(30, 33))
                  .order_by("temperature").values_list("temperature", flat=True)])
        self.out("Фільтр за датою 2026-10-05",
                 Measurement.objects.filter(measured_at__date=date(2026, 10, 5)).count())
        start = datetime(2026, 10, 5, 9, 0, tzinfo=timezone.utc)
        self.out("Фільтр measured_at >= 09:00 UTC",
                 Measurement.objects.filter(measured_at__gte=start).count())
        vent = Measurement.objects.filter(device__tags__name="Вентиляція")
        self.out("Фільтр через зв'язок device__tags__name='Вентиляція'",
                 f"вимірювань={vent.count()}, пристрої="
                 f"{list(vent.order_by('device__serial').values_list('device__serial', flat=True).distinct())}")
        self.out("Пристрої без вимірювань",
                 list(Device.objects.filter(measurements__isnull=True)
                      .values_list("serial", flat=True)))
        both = Device.objects.filter(tags__name__in=["Мережеве", "Вентиляція"])
        self.out("JOIN по M:N: count / distinct().count()",
                 f"{both.count()} / {both.distinct().count()}")
        # Агрегування
        total = Measurement.objects.aggregate(n=Count("id"), mean=Avg("temperature"),
                                              low=Min("temperature"), top=Max("temperature"))
        self.out("aggregate (усі)", {k: fmt(v) for k, v in total.items()})
        empty = c.measurements.aggregate(mean=Avg("temperature"))
        self.out("aggregate V05-C (без вимірювань)", {k: fmt(v) for k, v in empty.items()})
        rows = (Device.objects.annotate(
            n=Count("measurements"), mean=Avg("measurements__temperature"),
            top=Max("measurements__temperature"),
            over=Count("measurements", filter=Q(measurements__temperature__gt=THRESHOLD)))
            .order_by("serial"))
        with CaptureQueriesContext(connection) as ctx:
            data = list(rows)
        for d in data:
            self.out(f"annotate {d.serial}",
                     f"n={d.n} mean={fmt(d.mean)} max={fmt(d.top)} over35={d.over}")
        self.out("SQL-запитів для annotate усіх пристроїв", len(ctx.captured_queries))
        per_tag = Tag.objects.annotate(n=Count("devices")).order_by("name")
        self.out("Пристроїв на мітку", {t.name: t.n for t in per_tag})

    def crud_and_integrity(self):
        a = Device.objects.get(serial="V05-A")
        # CREATE
        new = Device.objects.create(name="Тимчасовий комутатор", serial="V05-TMP")
        Passport.objects.create(device=new, location="Полиця тимчасова")
        new.tags.add(Tag.objects.get(name="Резерв"))
        reading = Measurement.objects.create(
            device=new, temperature=Decimal("28.50"),
            measured_at=datetime(2026, 10, 5, 11, 0, tzinfo=timezone.utc))
        self.out("CREATE", self.counts())
        # READ
        self.out("READ", f"{new} теги={list(new.tags.values_list('name', flat=True))} "
                         f"паспорт={new.passport.location}")
        # UPDATE (save + refresh_from_db)
        reading.temperature = Decimal("29.75")
        reading.save()
        reading.refresh_from_db()
        self.out("UPDATE save()", fmt(reading.temperature))
        n = Measurement.objects.filter(device=new).update(temperature=Decimal("30.00"))
        reading.refresh_from_db()
        self.out("UPDATE QuerySet.update()", f"змінено рядків={n}, значення={fmt(reading.temperature)}")
        # PROTECT: пристрій із вимірюваннями видалити не можна
        try:
            new.delete()
        except ProtectedError as e:
            self.out("PROTECT delete(V05-TMP)",
                     f"ProtectedError, захищених об'єктів: {len(e.protected_objects)}")
        # DELETE вимірювання, потім пристрою -> CASCADE видаляє паспорт
        reading.delete()
        pk = new.pk
        new.delete()
        self.out("DELETE + CASCADE",
                 f"паспортів пристрою лишилось={Passport.objects.filter(device_id=pk).count()}, "
                 f"зв'язків M:N лишилось={Device.tags.through.objects.filter(device_id=pk).count()}")
        self.out("Після CRUD", self.counts())
        # Негативні перевірки
        bad = Measurement(device=a, temperature=Decimal("151"),
                          measured_at=datetime(2026, 10, 6, 8, 0, tzinfo=timezone.utc))
        try:
            bad.full_clean()
        except ValidationError as e:
            self.out("Рівень моделі full_clean(151)", f"ValidationError {sorted(e.message_dict)}")
        try:
            with transaction.atomic():
                bad.save()  # save() не викликає full_clean -> спрацьовує база
        except IntegrityError as e:
            self.out("Рівень БД save(151)", f"IntegrityError: {e}")
        try:
            with transaction.atomic():
                Measurement.objects.create(device=a, temperature=Decimal("30"),
                                           measured_at=datetime(2026, 10, 5, 8, 0, tzinfo=timezone.utc))
        except IntegrityError as e:
            self.out("Рівень БД дубль (device, measured_at)", f"IntegrityError: {e}")
        try:
            with transaction.atomic():
                Passport.objects.create(device=a, location="Другий паспорт")
        except IntegrityError as e:
            self.out("Рівень БД другий паспорт (1:1)", f"IntegrityError: {e}")
        try:
            with transaction.atomic():
                a.delete()
        except ProtectedError:
            self.out("PROTECT delete(V05-A)", f"ProtectedError; {self.counts()}")

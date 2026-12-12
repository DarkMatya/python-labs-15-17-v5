"""Завантаження вигаданих навчальних даних варіанта 5 з data/variant05.json.

    python manage.py load_variant

Повторний запуск нічого не дублює (update_or_create / get_or_create).
Кожне вимірювання перед збереженням перевіряється full_clean().
"""
import json
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from monitoring.models import Device, Measurement, Passport, Tag


class Command(BaseCommand):
    help = "Завантажити навчальні дані варіанта 5 (пристрої, паспорти, мітки, вимірювання)."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(settings.BASE_DIR / "data" / "variant05.json"))

    @transaction.atomic  # або всі дані, або нічого
    def handle(self, *args, **options):
        with open(options["file"], encoding="utf-8") as f:
            data = json.load(f)
        devices = {}
        for item in data["devices"]:
            devices[item["serial"]], _ = Device.objects.update_or_create(
                serial=item["serial"], defaults={"name": item["name"]})
        tags = {name: Tag.objects.get_or_create(name=name)[0] for name in data["tags"]}
        for serial, names in data["device_tags"].items():
            devices[serial].tags.set([tags[n] for n in names])
        for item in data["passports"]:
            Passport.objects.update_or_create(device=devices[item["serial"]],
                                              defaults={"location": item["location"]})
        added = 0
        for item in data["measurements"]:
            device = devices[item["serial"]]
            when = datetime.fromisoformat(item["measured_at"])
            if Measurement.objects.filter(device=device, measured_at=when).exists():
                continue
            m = Measurement(device=device, temperature=Decimal(item["temperature"]),
                            measured_at=when)
            m.full_clean()  # перевірка моделі до запису в базу
            m.save()
            added += 1
        self.stdout.write(
            f"Варіант {data['variant']}: Device={Device.objects.count()} "
            f"Passport={Passport.objects.count()} Tag={Tag.objects.count()} "
            f"Measurement={Measurement.objects.count()} (додано {added})")

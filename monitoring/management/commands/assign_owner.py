"""Явне призначення власника конкретному пристрою (ЛР18).

    python manage.py assign_owner <username> <serial>

Власника не беруть «першого користувача» і не задають однаковим для всіх:
команда змінює рівно один пристрій. Якщо пристрій уже має ІНШОГО власника,
зміна відхиляється (перепризначення - лише свідомо через /admin/).
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from monitoring.models import Device


class Command(BaseCommand):
    help = "Призначити користувача власником одного пристрою за serial."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("serial")

    def handle(self, *args, username, serial, **options):
        User = get_user_model()
        with transaction.atomic():
            try:
                user = User.objects.get(username=username)
                device = Device.objects.select_for_update().get(serial=serial)
            except User.DoesNotExist:
                raise CommandError(f"Користувача {username!r} немає")
            except Device.DoesNotExist:
                raise CommandError(f"Пристрою {serial!r} немає")
            if device.owner_id not in (None, user.pk):
                raise CommandError(f"Пристрій {serial} уже має іншого власника")
            device.owner = user
            device.save(update_fields=["owner"])
        self.stdout.write(f"{serial}: owner_id={device.owner_id} ({username})")

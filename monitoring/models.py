from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Поріг варіанта 5: перевищення - лише temperature > 35 (рівність не є перевищенням).
THRESHOLD = Decimal("35")


class Tag(models.Model):
    """Мітка (M:N з Device): «Мережеве», «Вентиляція», «Резерв»."""

    name = models.CharField("назва", max_length=40, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "мітка"
        verbose_name_plural = "мітки"

    def __str__(self):
        return self.name


class Device(models.Model):
    """Пристрій, що встановлений у кімнаті мережевого обладнання."""

    name = models.CharField("назва", max_length=80)
    # unique=True -> UNIQUE-індекс у таблиці; дублікат відхиляє сама база.
    serial = models.CharField("серійний номер", max_length=40, unique=True)
    # ЛР18: власник пристрою. null=True - старі пристрої лишаються без вигаданого
    # власника; PROTECT - не можна видалити користувача, якому належить пристрій.
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name="devices", null=True, blank=True,
                              verbose_name="власник")
    # M:N - Django створює проміжну таблицю monitoring_device_tags.
    tags = models.ManyToManyField(Tag, blank=True, related_name="devices", verbose_name="мітки")

    class Meta:
        ordering = ["serial"]
        verbose_name = "пристрій"
        verbose_name_plural = "пристрої"

    def __str__(self):
        return f"{self.name} ({self.serial})"


class Passport(models.Model):
    """Паспорт пристрою (1:1). Без пристрою паспорт не має сенсу -> CASCADE."""

    device = models.OneToOneField(Device, on_delete=models.CASCADE,
                                  related_name="passport", verbose_name="пристрій")
    location = models.CharField("розташування", max_length=120)

    class Meta:
        verbose_name = "паспорт"
        verbose_name_plural = "паспорти"

    def __str__(self):
        return f"Паспорт {self.device.serial}: {self.location}"


class Measurement(models.Model):
    """Вимірювання температури (1:N). Історію не можна втратити -> PROTECT."""

    device = models.ForeignKey(Device, on_delete=models.PROTECT,
                               related_name="measurements", verbose_name="пристрій")
    temperature = models.DecimalField("температура, °C", max_digits=5, decimal_places=2,
                                      validators=[MinValueValidator(Decimal("-80")),
                                                  MaxValueValidator(Decimal("150"))])
    measured_at = models.DateTimeField("час вимірювання")

    class Meta:
        ordering = ["-measured_at", "-pk"]
        verbose_name = "вимірювання"
        verbose_name_plural = "вимірювання"
        constraints = [
            # Той самий діапазон, що й у валідаторах, але на рівні бази даних.
            models.CheckConstraint(
                condition=models.Q(temperature__gte=-80, temperature__lte=150),
                name="measurement_temperature_range"),
            # Один пристрій не може мати два вимірювання в ту саму мить.
            models.UniqueConstraint(fields=["device", "measured_at"],
                                    name="measurement_unique_device_time"),
        ]

    @property
    def is_over(self):
        return self.temperature > THRESHOLD

    def __str__(self):
        return f"{self.device.serial} {self.temperature} °C"

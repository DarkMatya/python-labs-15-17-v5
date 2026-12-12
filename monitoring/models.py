from django.db import models


class Device(models.Model):
    """Пристрій, що встановлений у кімнаті мережевого обладнання."""

    name = models.CharField("назва", max_length=80)
    # unique=True -> UNIQUE-індекс у таблиці; дублікат відхиляє сама база.
    serial = models.CharField("серійний номер", max_length=40, unique=True)

    class Meta:
        ordering = ["serial"]
        verbose_name = "пристрій"
        verbose_name_plural = "пристрої"

    def __str__(self):
        return f"{self.name} ({self.serial})"

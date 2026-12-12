"""Форма нового вимірювання (ЛР18).

Захист від підміни пристрою: список вибору device будується лише з пристроїв
поточного користувача. Той самий queryset ModelChoiceField використовує і для
серверної перевірки надісланого ID, тому чужий, нічийний або неіснуючий ID
дає помилку поля device, а не новий запис. Прихованим полям owner/user_id
форма не довіряє - їх у формі просто немає.
"""
from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Device, Measurement

# Інженерний критерій якості: вимірювання не може бути з майбутнього.
# Допуск 5 хв - на розбіжність годинників датчика і сервера (NTP-синхронізація
# зазвичай тримає її в межах секунд, 5 хв - із запасом). Без цього критерію
# помилково введений рік (2062 замість 2026) назавжди став би «найновішим»
# вимірюванням пристрою і зіпсував би порядок та підсумки на сторінці.
MAX_CLOCK_SKEW = timedelta(minutes=5)


class MeasurementForm(forms.ModelForm):
    class Meta:
        model = Measurement
        fields = ["device", "temperature", "measured_at"]
        widgets = {"measured_at": forms.DateTimeInput(attrs={"type": "datetime-local"},
                                                      format="%Y-%m-%dT%H:%M")}
        help_texts = {"temperature": "Від −80 до 150 °C; перевищення порогу — понад 35 °C.",
                      "measured_at": "Час за Києвом; не пізніше ніж через 5 хв від поточного."}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Це і список вибору, і серверна перевірка надісланого ID.
        self.fields["device"].queryset = Device.objects.filter(owner=user).order_by("serial")

    def clean_measured_at(self):
        value = self.cleaned_data["measured_at"]
        if value > timezone.now() + MAX_CLOCK_SKEW:
            raise forms.ValidationError(
                "Час вимірювання не може бути в майбутньому (допуск 5 хв).",
                code="future")
        return value

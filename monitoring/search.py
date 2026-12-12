"""Пошук пристроїв за частиною назви.

SQLite порівнює LIKE без урахування регістру лише для латиниці, тому
name__icontains="мережа" НЕ знаходить «Мережа стійка». Тут порівняння
виконується в Python через str.casefold(), що працює для будь-якої мови.
Для навчального набору (кілька записів) це прийнятно; для великої
таблиці потрібен окремий нормалізований стовпець або інша СУБД.
"""


def normalize_query(raw):
    """Прибрати пробіли по краях; None -> порожній рядок."""
    return (raw or "").strip()


def filter_by_name(devices, query):
    """Порожній запит -> усі пристрої; інакше - ті, чия назва містить query."""
    query = normalize_query(query)
    if not query:
        return list(devices)
    needle = query.casefold()
    return [d for d in devices if needle in d.name.casefold()]

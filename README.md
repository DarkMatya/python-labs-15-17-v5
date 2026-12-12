# Моніторинг обладнання — ЛР15–18, варіант 5

Навчальний Django-проєкт дисципліни «Практикум Python».
Варіант 5: «Кімната мережевого обладнання». Усі пристрої, серійні номери
й облікові записи вигадані; паролів і токенів у репозиторії немає.

Стек: Django 6.1.2, SQLite; для порівняння — Flask 3.1.3 і FastAPI 0.162.0.
Django 6.1.x офіційно підтримує Python 3.12–3.14. Проєкт перевірено на
Python 3.14 (Linux) і на Python 3.15.1 (Windows 11) — див. звіти ЛР.

## Запуск у Windows (cmd), з папки проєкту

    py -3.15 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements-lock.txt
    .venv\Scripts\python.exe -m pip check
    .venv\Scripts\python.exe manage.py migrate
    .venv\Scripts\python.exe manage.py check
    .venv\Scripts\python.exe manage.py makemigrations --check --dry-run
    .venv\Scripts\python.exe manage.py test monitoring -v 2
    .venv\Scripts\python.exe -m unittest framework_examples.test_frameworks -v
    .venv\Scripts\python.exe manage.py test -v 2

Якщо є Python 3.14, замість `py -3.15` можна `py -3.14`.
Linux/macOS: `python3 -m venv .venv`, далі `.venv/bin/python ...`.

## Ручний запуск із формою вимірювань (ЛР18)

    .venv\Scripts\python.exe manage.py load_variant
    .venv\Scripts\python.exe manage.py createsuperuser
    .venv\Scripts\python.exe manage.py assign_owner <ваш_логін> V05-A
    .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000

Пароль у `createsuperuser` вводиться інтерактивно і ніде не зберігається.
Вхід: http://127.0.0.1:8000/admin/login/ , форма:
http://127.0.0.1:8000/measurements/new/ . Зупинка сервера — Ctrl+C.
Другого користувача й власника V05-B можна створити в /admin/.

## Контракт форми /measurements/new/

* Анонім → 302 на `/admin/login/?next=/measurements/new/`, запису немає.
* GET показує лише пристрої поточного користувача (`Device.objects.filter(owner=user)`).
* POST для власного пристрою з коректними даними → 302 на сторінку пристрою, +1 запис.
* Чужий, нічийний (owner=NULL) або неіснуючий ID → 200 з помилкою поля device, запису немає.
  Підроблені поля `owner`/`user_id` у POST ігноруються. Статус staff не обходить власника.
* Порожній POST → зв'язана форма з помилками всіх трьох полів.
* Без CSRF-токена → 403. PUT/DELETE → 405.
* Температура −80…150 °C (межі включно); дублікат (пристрій, час) відхиляється.
* Інженерний критерій якості: час вимірювання не пізніше ніж через 5 хв
  від поточного (допуск на розбіжність годинників).
* Перевищення порогу варіанта: лише temperature > 35 (35.00 — норма).

## Еволюція схеми

0001_initial (ЛР16, Device) → 0002_tag_passport_device_tags і 0003_measurement (ЛР17)
→ 0004_device_owner (ЛР18: nullable `Device.owner`, PROTECT). Старі пристрої
лишаються з owner=NULL; власника призначають явно (`assign_owner` або /admin/).
Етапи в Git: гілки `lr15`, `lr16`, `lr17`, `lr18`.

## Порівняльні Flask і FastAPI

    .venv\Scripts\python.exe -m flask --app framework_examples.flask_app run --port 5000
    .venv\Scripts\python.exe -m uvicorn framework_examples.fastapi_app:app --host 127.0.0.1 --port 8001

Обидва дають однаковий JSON для `/devices`, `/devices?q=...`, `/devices/<id>`.
Відмінності: для `/devices/abc` Flask повертає 404 (конвертер не збігся),
FastAPI — 422 (помилка валідації типу); FastAPI сам генерує `/openapi.json` і `/docs`.

## Залежності

* `requirements.txt` — прямі залежності.
* `requirements-lock.txt` — повний перевірений список точних версій для
  Windows і Linux (tzdata ставиться лише у Windows).

До Git не додаються `.venv`, `db.sqlite3`, `__pycache__`, `.env`.
SECRET_KEY у settings — публічна навчальна заглушка, не для розгортання.

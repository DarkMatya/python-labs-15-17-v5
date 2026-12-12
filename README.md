# Моніторинг обладнання — ЛР15–17, варіант 5

Навчальний Django-проєкт дисципліни «Практикум Python».
Варіант 5: «Кімната мережевого обладнання». Усі пристрої, серійні номери
й облікові записи вигадані; секретів у репозиторії немає.

Стек: Django 6.1.2, Flask 3.1.3 (для порівняння), SQLite.
Django 6.1.x офіційно підтримує Python 3.12–3.14, тому для проєкту
використовується окреме середовище Python 3.14 (основний Python курсу 3.15.1
лишається окремим).

## Запуск у Windows (cmd), з папки проєкту

    py -3.14 -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements-lock.txt
    .venv\Scripts\python.exe -m pip check
    .venv\Scripts\python.exe manage.py migrate
    .venv\Scripts\python.exe manage.py check
    .venv\Scripts\python.exe manage.py makemigrations --check --dry-run
    .venv\Scripts\python.exe manage.py test -v 2
    .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000

Сторінка: http://127.0.0.1:8000/ , адмінка: http://127.0.0.1:8000/admin/
(спершу `manage.py createsuperuser`, пароль вводиться інтерактивно і ніде
не зберігається). Зупинка сервера — Ctrl+C.

Linux/macOS: `python3.14 -m venv .venv`, далі `.venv/bin/python ...`.

## Навчальні дані та запити ORM (ЛР17)

    .venv\Scripts\python.exe manage.py load_variant
    .venv\Scripts\python.exe manage.py orm_report

`load_variant` завантажує data/variant05.json (3 пристрої, 2 паспорти,
3 мітки, 10 вимірювань; V05-C навмисно без вимірювань). Повторний запуск
нічого не дублює. `orm_report` друкує результати зв'язків, фільтрів,
агрегування, CRUD і негативних перевірок; зміни відкочуються.

Етапи в Git: теги `lr15`, `lr16`, `lr17`. Міграції: 0001_initial (Device),
0002_tag_passport_device_tags (1:1 і M:N), 0003_measurement (1:N).

## Порівняльний Flask-приклад

    .venv\Scripts\python.exe -m flask --app framework_examples.flask_app run --port 5000

## Залежності

* `requirements.txt` — прямі залежності (Django, Flask).
* `requirements-lock.txt` — повний перевірений список точних версій
  (`pip freeze` після встановлення в чисте середовище).

До Git не додаються `.venv`, `db.sqlite3`, `__pycache__`, `.env`.

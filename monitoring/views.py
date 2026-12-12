from django.http import HttpResponse
from django.views.decorators.http import require_safe

# ЛР15: перша власна сторінка без моделей і шаблонів.
# Моделі, шаблони та пошук додаються в ЛР16.
PAGE = """<!doctype html>
<html lang="uk"><head><meta charset="utf-8"><title>Моніторинг обладнання</title></head>
<body><h1>Моніторинг обладнання</h1>
<p>Варіант 5: кімната мережевого обладнання.</p>
<p>Застосунок monitoring підключено. Адміністрування: <a href="/admin/">/admin/</a></p>
</body></html>"""


@require_safe  # лише GET і HEAD; POST -> 405
def index(request):
    return HttpResponse(PAGE)

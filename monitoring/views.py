from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Max
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from .forms import MeasurementForm
from .models import THRESHOLD, Device
from .search import filter_by_name, normalize_query


@require_safe  # GET лише читає й фільтрує; POST -> 405
def index(request):
    q = normalize_query(request.GET.get("q"))
    # annotate: кількість, середня й максимальна температура рахуються
    # одним SQL-запитом з GROUP BY, а не окремим запитом на кожен рядок.
    devices = (Device.objects
               .annotate(n=Count("measurements"), mean=Avg("measurements__temperature"),
                         top=Max("measurements__temperature"))
               .order_by("serial"))
    devices = filter_by_name(devices, q)
    return render(request, "monitoring/index.html",
                  {"devices": devices, "q": q, "threshold": THRESHOLD})


@require_safe
def device_detail(request, pk):
    device = get_object_or_404(
        Device.objects.select_related("passport", "owner").prefetch_related("tags"), pk=pk)
    measurements = list(device.measurements.all())  # від найновішого
    stats = device.measurements.aggregate(n=Count("id"), mean=Avg("temperature"),
                                          top=Max("temperature"))
    over = sum(1 for m in measurements if m.is_over)
    passport = getattr(device, "passport", None)  # 1:1 може бути відсутнім
    return render(request, "monitoring/detail.html", {
        "device": device, "passport": passport, "measurements": measurements,
        "stats": stats, "over": over, "threshold": THRESHOLD})


@login_required  # анонім -> перенаправлення на /admin/login/?next=...
@require_http_methods(["GET", "POST"])  # PUT, DELETE тощо -> 405
def measurement_create(request):
    # user=request.user передається і на GET, і на POST: список пристроїв
    # і перевірка надісланого ID - лише серед власних пристроїв.
    # Порожній POST лишається зв'язаною формою з помилками всіх полів.
    data = request.POST if request.method == "POST" else None
    form = MeasurementForm(data, user=request.user)
    if request.method == "POST" and form.is_valid():
        measurement = form.save()
        return redirect("monitoring:detail", pk=measurement.device_id)
    return render(request, "monitoring/measurement_form.html", {"form": form})

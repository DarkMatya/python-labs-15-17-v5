from django.db.models import Avg, Count, Max
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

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
        Device.objects.select_related("passport").prefetch_related("tags"), pk=pk)
    measurements = list(device.measurements.all())  # від найновішого
    stats = device.measurements.aggregate(n=Count("id"), mean=Avg("temperature"),
                                          top=Max("temperature"))
    over = sum(1 for m in measurements if m.is_over)
    passport = getattr(device, "passport", None)  # 1:1 може бути відсутнім
    return render(request, "monitoring/detail.html", {
        "device": device, "passport": passport, "measurements": measurements,
        "stats": stats, "over": over, "threshold": THRESHOLD})

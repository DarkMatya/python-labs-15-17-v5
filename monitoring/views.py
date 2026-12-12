from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from .models import Device
from .search import filter_by_name, normalize_query


@require_safe  # GET лише читає й фільтрує; POST -> 405
def index(request):
    q = normalize_query(request.GET.get("q"))
    devices = filter_by_name(Device.objects.order_by("serial"), q)
    return render(request, "monitoring/index.html", {"devices": devices, "q": q})


@require_safe
def device_detail(request, pk):
    device = get_object_or_404(Device, pk=pk)  # немає запису -> 404
    return render(request, "monitoring/detail.html", {"device": device})

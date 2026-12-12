from django.urls import path

from . import views

app_name = "monitoring"
urlpatterns = [
    path("", views.index, name="index"),                           # / і /?q=...
    path("devices/<int:pk>/", views.device_detail, name="detail"),  # /devices/1/
    path("measurements/new/", views.measurement_create, name="create"),  # форма ЛР18
]

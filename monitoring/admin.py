from django.contrib import admin

from .models import Device, Measurement, Passport, Tag


class PassportInline(admin.StackedInline):
    model = Passport
    can_delete = True
    extra = 0


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ["name", "serial", "owner"]
    list_filter = ["owner"]
    search_fields = ["name", "serial"]
    filter_horizontal = ["tags"]
    inlines = [PassportInline]


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ["device", "temperature", "measured_at"]
    list_filter = ["device", "device__tags"]
    date_hierarchy = "measured_at"


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Passport)
class PassportAdmin(admin.ModelAdmin):
    list_display = ["device", "location"]

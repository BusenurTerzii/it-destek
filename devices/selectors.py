"""Cihazları okuyan sorgular."""

from django.db.models import Prefetch

from config.text import normalize

from .models import Device, DeviceAssignment
from .services import devices_of


def visible_devices(user):
    """Kullanıcının görmeye yetkili olduğu cihazlar."""
    return Device.objects.all() if user.is_agent else devices_of(user)


def filter_devices(devices, params):
    query = params.get("q", "").strip()
    if query:
        devices = devices.filter(search_text__contains=normalize(query))
    if params.get("status") in Device.Status.values:
        devices = devices.filter(status=params["status"])
    if params.get("type") in Device.Type.values:
        devices = devices.filter(type=params["type"])
    return devices


def with_holder(devices):
    """Cihazların kimde olduğunu tek ek sorguyla getirir (her satır için ayrı sorgu yapmaz)."""
    current = DeviceAssignment.objects.filter(returned_at__isnull=True).select_related("user")
    return devices.prefetch_related(Prefetch("assignments", queryset=current, to_attr="open_assignments"))

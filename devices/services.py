"""Cihaz kuralları. Ekranlar veriyi doğrudan değiştirmez, bu işlevleri çağırır."""

from django.db import transaction
from django.utils import timezone

from .models import Device, DeviceAssignment


class DeviceError(Exception):
    """Kural ihlali. Mesajı kullanıcıya gösterilir."""


@transaction.atomic  # zimmet kaydı ve cihaz durumu: ya ikisi de değişir ya hiçbiri
def assign_device(device_id, user, by):
    # select_for_update: iki yönetici aynı anda denerse ikincisi sırasını bekler
    device = Device.objects.select_for_update().get(pk=device_id)
    if device.status != Device.Status.AVAILABLE:
        raise DeviceError(f"Bu cihaz zimmetlenemez, durumu: {device.get_status_display()}.")
    if not user.is_active:
        raise DeviceError("Pasif kullanıcıya cihaz zimmetlenemez.")

    assignment = DeviceAssignment.objects.create(device=device, user=user, assigned_by=by)
    device.status = Device.Status.ASSIGNED
    device.save(update_fields=["status"])
    return assignment


@transaction.atomic
def return_device(device_id, by):
    device = Device.objects.select_for_update().get(pk=device_id)
    assignment = device.current_assignment
    if assignment is None:
        raise DeviceError("Bu cihaz kimseye zimmetli değil.")

    assignment.returned_at = timezone.now()
    assignment.returned_to = by
    assignment.save(update_fields=["returned_at", "returned_to"])
    device.status = Device.Status.AVAILABLE
    device.save(update_fields=["status"])
    return assignment


def devices_of(user):
    """Kullanıcının şu an üzerinde olan cihazlar."""
    return Device.objects.filter(assignments__user=user, assignments__returned_at__isnull=True)

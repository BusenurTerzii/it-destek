from django.contrib import admin

from .models import Device, DeviceAssignment


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("asset_tag", "name", "type", "status")
    list_filter = ("type", "status")
    search_fields = ("asset_tag", "name", "serial_number")
    # Durum zimmetle birlikte değişmeli, bu yüzden elle değiştirilmez
    readonly_fields = ("status",)


@admin.register(DeviceAssignment)
class DeviceAssignmentAdmin(admin.ModelAdmin):
    """Zimmet geçmişi yalnızca görüntülenir."""

    list_display = ("device", "user", "assigned_at", "returned_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

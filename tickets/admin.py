from django.contrib import admin

from .models import Ticket, TicketEvent


class ReadOnlyAdmin(admin.ModelAdmin):
    """Kayıtlar kurallara uyarak kendi ekranlarından değişir. Burada yalnızca görüntülenir."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Ticket)
class TicketAdmin(ReadOnlyAdmin):
    list_display = ("id", "title", "priority", "status", "requester", "assignee", "due_at")
    list_filter = ("status", "priority", "category")


@admin.register(TicketEvent)
class TicketEventAdmin(ReadOnlyAdmin):
    list_display = ("ticket", "actor", "action", "old_value", "new_value", "created_at")

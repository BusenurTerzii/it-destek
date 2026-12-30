from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "first_name", "last_name", "role", "department", "is_active")
    list_filter = ("role", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (("IT Destek", {"fields": ("role", "department")}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("IT Destek", {"fields": ("first_name", "last_name", "role", "department")}),
    )

    def has_delete_permission(self, request, obj=None):
        # Geçmiş kayıtlar bozulmasın: kullanıcı silinmez, pasif yapılır
        return False

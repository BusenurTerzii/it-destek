from django.conf import settings
from django.contrib.auth import logout
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse


class DemoGuard:
    """Demo hesapları yönetim paneline giremez. Demo modu kapatılınca açık oturumları da biter."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(request.user, "is_demo", False):
            if not settings.DEMO_MODE:
                logout(request)
                return redirect("login")
            if request.path.startswith(reverse("admin:index")):
                raise PermissionDenied
        return self.get_response(request)

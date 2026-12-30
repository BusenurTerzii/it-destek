from django.core.exceptions import PermissionDenied
from django.urls import reverse


class DemoAdminBlock:
    """Demo hesapları, yetkileri yanlışlıkla açılsa bile yönetim paneline giremez."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(reverse("admin:index")) and getattr(request.user, "is_demo", False):
            raise PermissionDenied
        return self.get_response(request)

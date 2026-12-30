from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from . import demo
from .models import User


class SiteLoginView(LoginView):
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        roles = [(value.lower(), label) for value, label in User.Role.choices]
        return super().get_context_data(demo_roles=roles if settings.DEMO_MODE else [], **kwargs)


@require_POST
def demo_login(request, role):
    """Parolasız giriş. Yalnızca demo modunda ve yalnızca demo hesaplarıyla."""
    username = demo.LOGIN_USERS.get(role.upper())
    if not settings.DEMO_MODE or username is None:
        raise Http404
    demo.refresh_if_old()
    user = get_object_or_404(User, username=username, is_demo=True)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.set_expiry(int(demo.MAX_AGE.total_seconds()))
    return redirect("tickets:list")

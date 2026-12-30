"""Sayfaları role göre koruyan süsleyiciler (decorator)."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def _role_required(has_role):
    def decorator(view):
        @login_required  # giriş yapmamışsa giriş sayfasına gönderir
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not has_role(request.user):
                raise PermissionDenied  # 403: giriş yapmış ama yetkisi yok
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


agent_required = _role_required(lambda user: user.is_agent)
manager_required = _role_required(lambda user: user.is_manager)

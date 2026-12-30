from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

urlpatterns = [
    path("giris/", LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    # Geçici ana sayfa: 4. adımda yerini arıza listesi alacak
    path("", login_required(TemplateView.as_view(template_name="home.html")), name="home"),
]

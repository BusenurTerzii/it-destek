from django.contrib.auth.views import LogoutView
from django.urls import path

from .views import SiteLoginView, demo_login

urlpatterns = [
    path("giris/", SiteLoginView.as_view(), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("demo/<str:role>/", demo_login, name="demo_login"),
]

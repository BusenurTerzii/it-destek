from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("cihazlar/", include("devices.urls")),
    path("pano/", include("dashboard.urls")),
    path("", include("tickets.urls")),
]

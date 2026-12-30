from django.urls import path

from . import views

app_name = "devices"

urlpatterns = [
    path("", views.device_list, name="list"),
    path("yeni/", views.device_new, name="new"),
    path("<int:pk>/", views.device_detail, name="detail"),
    path("<int:pk>/duzenle/", views.device_edit, name="edit"),
    path("<int:pk>/zimmetle/", views.device_assign, name="assign"),
    path("<int:pk>/iade/", views.device_return, name="return"),
]

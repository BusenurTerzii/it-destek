from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.ticket_list, name="list"),
    path("ariza/yeni/", views.ticket_new, name="new"),
    path("ariza/<int:pk>/", views.ticket_detail, name="detail"),
    path("ariza/<int:pk>/ustlen/", views.ticket_claim, name="claim"),
    path("ariza/<int:pk>/ata/", views.ticket_assign, name="assign"),
    path("ariza/<int:pk>/oncelik/", views.ticket_priority, name="priority"),
    path("ariza/<int:pk>/coz/", views.ticket_resolve, name="resolve"),
    path("ariza/<int:pk>/yeniden-ac/", views.ticket_reopen, name="reopen"),
    path("ariza/<int:pk>/not/", views.ticket_comment, name="comment"),
]

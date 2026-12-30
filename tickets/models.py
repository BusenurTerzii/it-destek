from django.conf import settings
from django.db import models
from django.utils import timezone

from config.text import normalize
from devices.models import Device


class Ticket(models.Model):
    """Bir arıza kaydı."""

    class Status(models.TextChoices):
        NEW = "NEW", "Yeni"
        IN_PROGRESS = "IN_PROGRESS", "İşlemde"
        RESOLVED = "RESOLVED", "Çözüldü"

    class Priority(models.TextChoices):
        LOW = "LOW", "Düşük"
        MEDIUM = "MEDIUM", "Orta"
        HIGH = "HIGH", "Yüksek"
        CRITICAL = "CRITICAL", "Kritik"

    class Category(models.TextChoices):
        HARDWARE = "HARDWARE", "Donanım"
        SOFTWARE = "SOFTWARE", "Yazılım"
        NETWORK = "NETWORK", "Ağ"
        ACCESS = "ACCESS", "Hesap / erişim"
        OTHER = "OTHER", "Diğer"

    title = models.CharField("başlık", max_length=150)
    description = models.TextField("açıklama", max_length=5000)
    category = models.CharField("kategori", max_length=10, choices=Category.choices)
    priority = models.CharField("öncelik", max_length=10, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField("durum", max_length=12, choices=Status.choices, default=Status.NEW)
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="tickets", verbose_name="bildiren"
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True,
        related_name="assigned_tickets", verbose_name="görevli",
    )
    device = models.ForeignKey(
        Device, models.PROTECT, null=True, blank=True, related_name="tickets", verbose_name="cihaz"
    )
    created_at = models.DateTimeField("açılış", default=timezone.now)
    # Süre buradan sayılır. Açılışla aynıdır, kayıt yeniden açılınca yenilenir.
    sla_started_at = models.DateTimeField("süre başlangıcı")
    due_at = models.DateTimeField("son tarih")
    resolved_at = models.DateTimeField("çözüm tarihi", null=True, blank=True)
    resolution = models.TextField("çözüm", max_length=5000, blank=True)
    search_text = models.TextField(editable=False, default="")

    class Meta:
        verbose_name = "arıza kaydı"
        verbose_name_plural = "arıza kayıtları"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "due_at"])]

    def save(self, *args, **kwargs):
        self.search_text = normalize(f"{self.title} {self.description}")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"#{self.pk} {self.title}"


class TicketComment(models.Model):
    ticket = models.ForeignKey(Ticket, models.CASCADE, related_name="comments", verbose_name="kayıt")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="yazan")
    body = models.TextField("not", max_length=5000)
    is_internal = models.BooleanField("yalnızca IT ekibi görür", default=False)
    created_at = models.DateTimeField("tarih", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "not"
        verbose_name_plural = "notlar"
        ordering = ["created_at", "pk"]


class TicketEvent(models.Model):
    """Kayıt geçmişi: kim, ne zaman, neyi değiştirdi. Yalnızca eklenir."""

    class Action(models.TextChoices):
        CLAIMED = "CLAIMED", "üstlendi"
        ASSIGNED = "ASSIGNED", "görevliyi değiştirdi"
        PRIORITY = "PRIORITY", "önceliği değiştirdi"
        RESOLVED = "RESOLVED", "çözdü"
        REOPENED = "REOPENED", "yeniden açtı"

    ticket = models.ForeignKey(Ticket, models.CASCADE, related_name="events", verbose_name="kayıt")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="yapan")
    action = models.CharField("işlem", max_length=10, choices=Action.choices)
    old_value = models.TextField("eski değer", blank=True)
    new_value = models.TextField("yeni değer", blank=True)
    created_at = models.DateTimeField("tarih", default=timezone.now, editable=False)

    class Meta:
        verbose_name = "geçmiş kaydı"
        verbose_name_plural = "geçmiş kayıtları"
        ordering = ["created_at", "pk"]

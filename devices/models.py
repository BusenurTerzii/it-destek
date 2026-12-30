from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from config.text import normalize


class Device(models.Model):
    class Type(models.TextChoices):
        LAPTOP = "LAPTOP", "Dizüstü"
        DESKTOP = "DESKTOP", "Masaüstü"
        MONITOR = "MONITOR", "Monitör"
        PRINTER = "PRINTER", "Yazıcı"
        PHONE = "PHONE", "Telefon"
        OTHER = "OTHER", "Diğer"

    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Boşta"
        ASSIGNED = "ASSIGNED", "Zimmetli"
        IN_REPAIR = "IN_REPAIR", "Tamirde"
        RETIRED = "RETIRED", "Kullanım dışı"

    asset_tag = models.CharField("demirbaş no", max_length=30, unique=True)
    name = models.CharField("ad", max_length=100)
    type = models.CharField("tür", max_length=10, choices=Type.choices)
    serial_number = models.CharField("seri no", max_length=100, blank=True)
    status = models.CharField("durum", max_length=10, choices=Status.choices, default=Status.AVAILABLE)

    is_demo = models.BooleanField(editable=False, default=False)
    search_text = models.TextField(editable=False, default="")

    class Meta:
        verbose_name = "cihaz"
        verbose_name_plural = "cihazlar"
        ordering = ["asset_tag"]

    @property
    def current_assignment(self):
        """Cihaz şu an kimdeyse o zimmet kaydı, kimsede değilse None."""
        return self.assignments.filter(returned_at__isnull=True).first()

    def save(self, *args, **kwargs):
        self.search_text = normalize(f"{self.asset_tag} {self.name} {self.serial_number}")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.asset_tag} · {self.name}"


class DeviceAssignment(models.Model):
    """Bir cihazın bir kişide kaldığı dönem. İade edilince silinmez, tarihi yazılır."""

    # PROTECT: geçmişi olan cihaz veya kullanıcı silinemez
    device = models.ForeignKey(
        Device, models.PROTECT, related_name="assignments", verbose_name="cihaz"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="assignments", verbose_name="kullanıcı"
    )
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, related_name="+", verbose_name="zimmetleyen"
    )
    assigned_at = models.DateTimeField("zimmet tarihi", default=timezone.now, editable=False)
    returned_at = models.DateTimeField("iade tarihi", null=True, blank=True)
    returned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True, related_name="+",
        verbose_name="iadeyi alan",
    )

    class Meta:
        verbose_name = "zimmet"
        verbose_name_plural = "zimmetler"
        ordering = ["-assigned_at"]
        constraints = [
            # Son güvence: kodda hata olsa bile veritabanı ikinci açık zimmeti reddeder
            models.UniqueConstraint(
                fields=["device"],
                condition=Q(returned_at__isnull=True),
                name="cihaz_basina_tek_acik_zimmet",
            )
        ]

    def __str__(self):
        return f"{self.device} → {self.user}"

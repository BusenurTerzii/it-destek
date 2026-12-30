from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Django'nun hazır kullanıcısına rol ve departman ekler."""

    class Role(models.TextChoices):
        EMPLOYEE = "EMPLOYEE", "Çalışan"
        AGENT = "AGENT", "IT görevlisi"
        MANAGER = "MANAGER", "Yönetici"

    role = models.CharField("rol", max_length=10, choices=Role.choices, default=Role.EMPLOYEE)
    department = models.CharField("departman", max_length=100, blank=True)
    is_demo = models.BooleanField("demo hesabı", default=False)

    @property
    def is_agent(self):
        """IT ekibinden mi? Yönetici, görevlinin yapabildiği her şeyi yapabilir."""
        return self.role in (self.Role.AGENT, self.Role.MANAGER)

    @property
    def is_manager(self):
        return self.role == self.Role.MANAGER

    def __str__(self):
        return self.get_full_name() or self.username

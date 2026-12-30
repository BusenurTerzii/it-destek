"""SLA: arızanın önceliğine göre en geç ne zaman çözülmesi gerektiği."""

from datetime import timedelta

from django.utils import timezone

SLA_HOURS = {"CRITICAL": 4, "HIGH": 8, "MEDIUM": 24, "LOW": 72}


def due_at(start, priority):
    return start + timedelta(hours=SLA_HOURS[priority])


def state(ticket, now=None):
    """Kaydın süre durumu.

    Açık kayıt:     "ok", "warning" (sürenin dörtte birinden azı kaldı) veya "late"
    Çözülmüş kayıt: "met" (süresinde çözüldü) veya "missed"
    """
    if ticket.resolved_at:
        return "met" if ticket.resolved_at <= ticket.due_at else "missed"

    remaining = ticket.due_at - (now or timezone.now())
    if remaining < timedelta(0):
        return "late"
    if remaining < timedelta(hours=SLA_HOURS[ticket.priority]) / 4:
        return "warning"
    return "ok"

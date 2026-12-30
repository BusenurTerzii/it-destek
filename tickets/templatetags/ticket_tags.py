from django import template
from django.utils import timezone

from tickets import sla

register = template.Library()


def _duration(delta):
    minutes = int(delta.total_seconds() // 60)
    if minutes < 60:
        return f"{minutes} dk"
    if minutes < 48 * 60:
        return f"{minutes // 60} saat"
    return f"{minutes // (24 * 60)} gün"


def sla_text(ticket, now=None):
    now = now or timezone.now()
    state = sla.state(ticket, now)
    if state == "met":
        return "Süresinde çözüldü"
    if state == "missed":
        return "Geç çözüldü"
    if state == "late":
        return f"{_duration(now - ticket.due_at)} gecikti"
    return f"{_duration(ticket.due_at - now)} kaldı"


@register.inclusion_tag("tickets/_sla.html")
def sla_badge(ticket):
    return {"text": sla_text(ticket), "state": sla.state(ticket)}

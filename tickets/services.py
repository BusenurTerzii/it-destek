"""Arıza kaydının kuralları. Ekranlar veriyi doğrudan değiştirmez, bu işlevleri çağırır.

Akış: Yeni -> İşlemde -> Çözüldü, gerekirse yeniden açılıp İşlemde olur.
Kimin hangi işlemi yapabileceğini ekranlar (views) denetler.
"""

from django.db import transaction
from django.utils import timezone

from devices.services import devices_of

from . import sla
from .models import Ticket, TicketComment, TicketEvent

Status = Ticket.Status
Action = TicketEvent.Action
MAX_TEXT = 5000


class TicketError(Exception):
    """Kural ihlali. Mesajı kullanıcıya gösterilir."""


def _locked(ticket_id):
    """Kaydı, işlem bitene kadar başkası değiştiremesin diye kilitleyerek getirir."""
    return Ticket.objects.select_for_update().get(pk=ticket_id)


def _log(ticket, actor, action, old="", new=""):
    TicketEvent.objects.create(
        ticket=ticket, actor=actor, action=action, old_value=str(old), new_value=str(new)
    )


def _clean(text, empty_message):
    text = text.replace("\x00", "").strip()  # PostgreSQL metinde NUL karakterini kabul etmez
    if not text:
        raise TicketError(empty_message)
    if len(text) > MAX_TEXT:
        raise TicketError(f"Metin en fazla {MAX_TEXT} karakter olabilir.")
    return text


def create_ticket(requester, title, description, category, device=None):
    if device and not requester.is_agent and not devices_of(requester).filter(pk=device.pk).exists():
        raise TicketError("Bu cihaz artık üzerinizde görünmüyor. Cihazı yeniden seçin.")

    now = timezone.now()
    priority = Ticket.Priority.MEDIUM  # önceliği IT ekibi belirler
    return Ticket.objects.create(
        requester=requester, title=title, description=description, category=category, device=device,
        priority=priority, created_at=now, sla_started_at=now, due_at=sla.due_at(now, priority),
    )


@transaction.atomic
def claim(ticket_id, agent):
    # Koşul ve değişiklik tek sorguda: aynı anda iki kişi basarsa yalnızca biri kazanır
    updated = Ticket.objects.filter(pk=ticket_id, status=Status.NEW, assignee=None).update(
        status=Status.IN_PROGRESS, assignee=agent
    )
    if not updated:
        raise TicketError("Bu kayıt zaten üstlenildi")
    ticket = Ticket.objects.get(pk=ticket_id)
    _log(ticket, agent, Action.CLAIMED, new=agent)
    return ticket


@transaction.atomic
def assign(ticket_id, assignee, by):
    ticket = _locked(ticket_id)
    if ticket.status == Status.RESOLVED:
        raise TicketError("Çözülmüş kayıt atanamaz, önce yeniden açın.")
    if not (assignee.is_active and assignee.is_agent):
        raise TicketError("Kayıt yalnızca etkin bir IT görevlisine atanabilir.")

    old = ticket.assignee or ""
    ticket.assignee = assignee
    ticket.status = Status.IN_PROGRESS
    ticket.save(update_fields=["assignee", "status"])
    _log(ticket, by, Action.ASSIGNED, old, assignee)
    return ticket


@transaction.atomic
def change_priority(ticket_id, priority, by):
    if priority not in Ticket.Priority.values:
        raise TicketError("Geçersiz öncelik.")
    ticket = _locked(ticket_id)
    if ticket.status == Status.RESOLVED:
        raise TicketError("Çözülmüş kaydın önceliği değiştirilemez.")

    old = ticket.get_priority_display()
    ticket.priority = priority
    ticket.due_at = sla.due_at(ticket.sla_started_at, priority)
    ticket.save(update_fields=["priority", "due_at"])
    _log(ticket, by, Action.PRIORITY, old, ticket.get_priority_display())
    return ticket


@transaction.atomic
def resolve(ticket_id, resolution, by):
    resolution = _clean(resolution, "Sorunun nasıl çözüldüğünü yazın.")
    ticket = _locked(ticket_id)
    if ticket.status != Status.IN_PROGRESS:
        raise TicketError("Yalnızca işlemdeki kayıt çözülebilir.")

    ticket.status = Status.RESOLVED
    ticket.resolved_at = timezone.now()
    ticket.resolution = resolution
    ticket.save(update_fields=["status", "resolved_at", "resolution"])
    _log(ticket, by, Action.RESOLVED, new=resolution)
    return ticket


@transaction.atomic
def reopen(ticket_id, by):
    ticket = _locked(ticket_id)
    if ticket.status != Status.RESOLVED:
        raise TicketError("Yalnızca çözülmüş kayıt yeniden açılabilir.")

    # Eski çözüm metni geçmişte durur. Süre baştan başlar.
    ticket.status = Status.IN_PROGRESS
    ticket.resolved_at = None
    ticket.resolution = ""
    ticket.sla_started_at = timezone.now()
    ticket.due_at = sla.due_at(ticket.sla_started_at, ticket.priority)
    ticket.save(update_fields=["status", "resolved_at", "resolution", "sla_started_at", "due_at"])
    _log(ticket, by, Action.REOPENED)
    return ticket


def add_comment(ticket, author, body, is_internal=False):
    body = _clean(body, "Not boş olamaz.")
    return TicketComment.objects.create(
        ticket=ticket, author=author, body=body,
        is_internal=is_internal and author.is_agent,  # çalışan, ekip içi not yazamaz
    )

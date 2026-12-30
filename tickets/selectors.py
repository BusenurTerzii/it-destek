"""Kayıtları okuyan sorgular."""

from django.db.models import Case, F, Q, When

from config.text import normalize

from .models import Ticket


def visible_tickets(user):
    """Kullanıcının görmeye yetkili olduğu kayıtlar. Her ekran buradan başlar."""
    tickets = Ticket.objects.select_related("requester", "assignee", "device")
    return tickets if user.is_agent else tickets.filter(requester=user)


def filter_tickets(tickets, user, params):
    """Listedeki arama ve süzgeçler. Geçersiz değerler yok sayılır."""
    query = params.get("q", "").strip()
    if query:
        match = Q(search_text__contains=normalize(query))
        number = query.lstrip("#")
        if number.isdecimal() and len(number) < 10:
            match |= Q(pk=int(number))
        tickets = tickets.filter(match)
    if params.get("status") in Ticket.Status.values:
        tickets = tickets.filter(status=params["status"])
    if params.get("priority") in Ticket.Priority.values:
        tickets = tickets.filter(priority=params["priority"])
    if params.get("mine"):
        tickets = tickets.filter(assignee=user)
    return tickets


def order_by_urgency(tickets):
    """Önce açık kayıtlar (son tarihi en yakın olan üstte), sonra en yeni çözülenler."""
    resolved = Ticket.Status.RESOLVED
    return tickets.order_by(
        Case(When(status=resolved, then=1), default=0),
        Case(When(status=resolved, then=None), default=F("due_at")),
        "-resolved_at",
        "-pk",
    )

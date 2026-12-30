"""Arıza ekranları. Burada yetki denetlenir, kurallar services.py içindedir."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import agent_required, manager_required

from . import services
from .forms import TicketForm
from .models import Ticket
from .selectors import filter_tickets, order_by_urgency, visible_tickets


@login_required
def ticket_list(request):
    tickets = filter_tickets(visible_tickets(request.user), request.user, request.GET)
    page = Paginator(order_by_urgency(tickets), 25).get_page(request.GET.get("page"))
    return render(request, "tickets/list.html", {
        "page": page, "statuses": Ticket.Status.choices, "priorities": Ticket.Priority.choices,
    })


@login_required
def ticket_new(request):
    form = TicketForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            ticket = services.create_ticket(request.user, **form.cleaned_data)
        except services.TicketError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Arıza kaydınız açıldı. IT ekibi en kısa sürede ilgilenecek.")
            return redirect("tickets:detail", ticket.pk)
    return render(request, "tickets/new.html", {"form": form})


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(visible_tickets(request.user), pk=pk)
    comments = ticket.comments.select_related("author")
    if not request.user.is_agent:
        comments = comments.filter(is_internal=False)
    # Notlar ve geçmiş tek zaman çizelgesinde
    timeline = sorted([*comments, *ticket.events.select_related("actor")], key=lambda item: item.created_at)
    agents = User.objects.filter(role__in=[User.Role.AGENT, User.Role.MANAGER], is_active=True)
    return render(request, "tickets/detail.html", {
        "ticket": ticket, "timeline": timeline, "priorities": Ticket.Priority.choices,
        "agents": agents.order_by("first_name", "username") if request.user.is_manager else [],
    })


def _run(request, pk, action, success):
    """İşlemi dener, sonucu veya kural hatasını mesaj olarak gösterip kayda döner."""
    ticket = get_object_or_404(visible_tickets(request.user), pk=pk)
    try:
        action(ticket)
    except services.TicketError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, success)
    return redirect("tickets:detail", pk)


@require_POST
@agent_required
def ticket_claim(request, pk):
    return _run(request, pk, lambda t: services.claim(t.pk, request.user), "Kaydı üstlendiniz.")


@require_POST
@manager_required
def ticket_assign(request, pk):
    chosen = request.POST.get("assignee", "")
    assignee = get_object_or_404(User, pk=chosen if chosen.isdecimal() else 0)
    return _run(request, pk, lambda t: services.assign(t.pk, assignee, by=request.user), "Kayıt atandı.")


@require_POST
@agent_required
def ticket_priority(request, pk):
    priority = request.POST.get("priority", "")
    return _run(request, pk, lambda t: services.change_priority(t.pk, priority, by=request.user),
                "Öncelik ve son tarih güncellendi.")


@require_POST
@agent_required
def ticket_resolve(request, pk):
    resolution = request.POST.get("resolution", "")
    return _run(request, pk, lambda t: services.resolve(t.pk, resolution, by=request.user), "Kayıt çözüldü.")


@require_POST
@login_required
def ticket_reopen(request, pk):
    return _run(request, pk, lambda t: services.reopen(t.pk, by=request.user), "Kayıt yeniden açıldı.")


@require_POST
@login_required
def ticket_comment(request, pk):
    body, internal = request.POST.get("body", ""), bool(request.POST.get("is_internal"))
    return _run(request, pk, lambda t: services.add_comment(t, request.user, body, internal), "Not eklendi.")

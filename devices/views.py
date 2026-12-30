"""Cihaz ekranları. Burada yetki denetlenir, kurallar services.py içindedir."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import manager_required
from tickets.selectors import order_by_urgency, visible_tickets

from . import services
from .forms import DeviceForm
from .models import Device
from .selectors import filter_devices, visible_devices, with_holder


@login_required
def device_list(request):
    devices = with_holder(filter_devices(visible_devices(request.user), request.GET))
    return render(request, "devices/list.html", {
        "page": Paginator(devices, 25).get_page(request.GET.get("page")),
        "statuses": Device.Status.choices, "types": Device.Type.choices,
    })


@login_required
def device_detail(request, pk):
    device = get_object_or_404(visible_devices(request.user), pk=pk)
    user = request.user
    return render(request, "devices/detail.html", {
        "device": device,
        "current": device.current_assignment,
        "history": device.assignments.select_related("user") if user.is_agent else None,
        "tickets": order_by_urgency(visible_tickets(user).filter(device=device))[:20],
        "people": User.objects.filter(is_active=True).order_by("first_name", "username") if user.is_manager else [],
    })


@manager_required
def device_new(request):
    form = DeviceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.instance.is_demo = request.user.is_demo  # demo ziyaretçisinin eklediği cihaz sonra silinir
        device = form.save()
        messages.success(request, "Cihaz eklendi.")
        return redirect("devices:detail", device.pk)
    return render(request, "devices/form.html", {"form": form})


@manager_required
@transaction.atomic
def device_edit(request, pk):
    # Kilit: düzenleme sürerken cihaz başka bir sekmede zimmetlenemesin
    device = get_object_or_404(Device.objects.select_for_update(), pk=pk)
    form = DeviceForm(request.POST or None, instance=device)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Cihaz güncellendi.")
        return redirect("devices:detail", pk)
    return render(request, "devices/form.html", {"form": form, "device": get_object_or_404(Device, pk=pk)})


@require_POST
@manager_required
def device_assign(request, pk):
    get_object_or_404(Device, pk=pk)
    chosen = request.POST.get("user", "")
    person = get_object_or_404(User, pk=chosen if chosen.isdecimal() else 0)
    try:
        services.assign_device(pk, person, by=request.user)
    except services.DeviceError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Cihaz zimmetlendi: {person}.")
    return redirect("devices:detail", pk)


@require_POST
@manager_required
def device_return(request, pk):
    get_object_or_404(Device, pk=pk)
    try:
        services.return_device(pk, by=request.user)
    except services.DeviceError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Cihaz iade alındı.")
    return redirect("devices:detail", pk)

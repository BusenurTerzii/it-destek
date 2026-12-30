"""Panodaki sayılar. Ekrandan bağımsızdır, bu yüzden kolayca test edilir."""

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from django.db.models.functions import TruncDate
from django.utils import timezone

from tickets.models import Ticket

DAYS = 30


def _count_by_day(tickets, field):
    """{gün: kayıt sayısı}. Gün, İstanbul saatine göre belirlenir."""
    rows = tickets.annotate(day=TruncDate(field)).order_by("day").values_list("day").annotate(Count("pk"))
    return dict(rows)


def summary(now=None):
    """Açık kayıtlar şu anki durumu, diğer sayılar son 30 günü anlatır."""
    now = now or timezone.now()
    today = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=DAYS - 1)

    still_open = Ticket.objects.exclude(status=Ticket.Status.RESOLVED)
    created = Ticket.objects.filter(created_at__gte=start)
    resolved = Ticket.objects.filter(resolved_at__gte=start)

    resolved_count = resolved.count()
    on_time = resolved.filter(resolved_at__lte=F("due_at")).count()
    average = resolved.aggregate(
        value=Avg(ExpressionWrapper(F("resolved_at") - F("created_at"), output_field=DurationField()))
    )["value"]

    labels = dict(Ticket.Category.choices)
    categories = created.values_list("category").annotate(total=Count("pk")).order_by("-total", "category")

    created_by_day = _count_by_day(created, "created_at")
    resolved_by_day = _count_by_day(resolved, "resolved_at")
    days = [(start + timedelta(days=i)).date() for i in range(DAYS)]

    return {
        "open": still_open.count(),
        "late": still_open.filter(due_at__lt=now).count(),
        # Hiç çözülen yoksa yüzde hesaplanamaz (sıfıra bölme)
        "sla_percent": round(100 * on_time / resolved_count) if resolved_count else None,
        "avg_resolution_hours": round(average.total_seconds() / 3600, 1) if average is not None else None,
        "by_category": [(labels[category], total) for category, total in categories],
        "daily": [(day, created_by_day.get(day, 0), resolved_by_day.get(day, 0)) for day in days],
    }

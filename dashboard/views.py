from django.shortcuts import render
from django.utils.formats import date_format

from accounts.permissions import manager_required

from .metrics import summary


@manager_required
def index(request):
    data = summary()
    largest = max((total for _, total in data["by_category"]), default=0)
    return render(request, "dashboard/index.html", {
        **data,
        "categories": [(label, total, round(100 * total / largest)) for label, total in data["by_category"]],
        "has_daily": any(opened or resolved for _, opened, resolved in data["daily"]),
        "chart": {
            "labels": [date_format(day, "j M") for day, _, _ in data["daily"]],
            "opened": [opened for _, opened, _ in data["daily"]],
            "resolved": [resolved for _, _, resolved in data["daily"]],
        },
    })

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from dashboard.metrics import summary
from tickets.models import Ticket

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=ZoneInfo("Europe/Istanbul"))


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("ayse")
        cls.agent = User.objects.create_user("agent", role=User.Role.AGENT)
        cls.manager = User.objects.create_user("yonetici", role=User.Role.MANAGER)

    def ticket(self, created, due_hours=24, resolved_after=None, category="HARDWARE"):
        return Ticket.objects.create(
            requester=self.user, title="x", description="x", category=category,
            created_at=created, sla_started_at=created, due_at=created + timedelta(hours=due_hours),
            status="NEW" if resolved_after is None else "RESOLVED",
            resolved_at=None if resolved_after is None else created + timedelta(hours=resolved_after),
        )

    def test_numbers(self):
        start = NOW - timedelta(days=3)
        for hours in (2, 4, 6, 30):  # dördüncüsü 24 saatlik süreyi aşıyor
            self.ticket(start, resolved_after=hours)
        self.ticket(start)  # gecikmiş
        self.ticket(NOW - timedelta(hours=1), category="NETWORK")
        result = summary(NOW)
        self.assertEqual((result["open"], result["late"]), (2, 1))
        self.assertEqual(result["sla_percent"], 75)
        self.assertEqual(result["avg_resolution_hours"], 10.5)
        self.assertEqual(result["by_category"], [("Donanım", 5), ("Ağ", 1)])

    def test_only_last_30_days_count(self):
        self.ticket(NOW - timedelta(days=60), resolved_after=100)
        old_but_open = self.ticket(NOW - timedelta(days=60))
        result = summary(NOW)
        self.assertIsNone(result["sla_percent"])
        self.assertEqual(result["by_category"], [])
        # Açık kayıt ne kadar eski olursa olsun sayılır
        self.assertEqual((old_but_open.status, result["open"], result["late"]), ("NEW", 1, 1))

    def test_daily_uses_istanbul_days(self):
        midnight = NOW.replace(hour=0)
        self.ticket(midnight - timedelta(minutes=30), resolved_after=1)  # dün açıldı, bugün çözüldü
        daily = summary(NOW)["daily"]
        self.assertEqual(len(daily), 30)
        self.assertEqual(daily[-1], (NOW.date(), 0, 1))
        self.assertEqual(daily[-2], (NOW.date() - timedelta(days=1), 1, 0))

    def test_empty_dashboard(self):
        result = summary(NOW)
        self.assertIsNone(result["sla_percent"])
        self.assertIsNone(result["avg_resolution_hours"])
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse("dashboard:index")), "Henüz veri yok")

    def test_page_shows_data(self):
        self.ticket(datetime.now(ZoneInfo("Europe/Istanbul")) - timedelta(hours=3), resolved_after=1)
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard:index"))
        self.assertContains(response, "%100")
        self.assertContains(response, "Donanım")

    def test_only_manager(self):
        for user, status in ((self.user, 403), (self.agent, 403), (self.manager, 200)):
            self.client.force_login(user)
            with self.subTest(user=user):
                self.assertEqual(self.client.get(reverse("dashboard:index")).status_code, status)

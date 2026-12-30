from datetime import timedelta

from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from devices.models import Device
from devices.services import assign_device, return_device
from tickets import services
from tickets.models import Ticket
from tickets.templatetags.ticket_tags import sla_text
from tickets.text import normalize


class NormalizeTests(SimpleTestCase):
    def test_turkish_letters(self):
        self.assertEqual(normalize("ISINMA"), normalize("ısınma"))
        self.assertEqual(normalize("İNTERNET"), normalize("internet"))
        self.assertEqual(normalize("WIFI"), normalize("wifi"))
        self.assertEqual(normalize("Şifre"), normalize("sifre"))


class SlaTextTests(SimpleTestCase):
    def test_remaining_and_late(self):
        now = timezone.now()
        cases = {
            timedelta(minutes=40): "40 dk kaldı",
            timedelta(hours=5, minutes=50): "5 saat kaldı",
            timedelta(hours=71): "2 gün kaldı",
            -timedelta(hours=3): "3 saat gecikti",
        }
        for delta, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(sla_text(Ticket(priority="LOW", due_at=now + delta), now), expected)


class TicketViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ayse = User.objects.create_user("ayse")
        cls.can = User.objects.create_user("can")
        cls.agent = User.objects.create_user("agent", role=User.Role.AGENT)
        cls.manager = User.objects.create_user("yonetici", role=User.Role.MANAGER)
        cls.ticket = cls.make(cls.ayse, "Yazıcı çalışmıyor")

    @staticmethod
    def make(user, title, description="Açıklama"):
        return services.create_ticket(user, title, description, "HARDWARE")

    def url(self, name, ticket=None):
        return reverse(f"tickets:{name}", args=[(ticket or self.ticket).pk])

    def titles(self, **params):
        response = self.client.get(reverse("tickets:list"), params)
        return [t.title for t in response.context["page"]]

    # Yetkiler
    def test_employee_sees_only_own_tickets(self):
        self.client.force_login(self.can)
        self.assertEqual(self.titles(), [])
        self.assertEqual(self.client.get(self.url("detail")).status_code, 404)
        for name in ("comment", "reopen"):
            with self.subTest(name=name):
                self.assertEqual(self.client.post(self.url(name), {"body": "x"}).status_code, 404)

    def test_employee_cannot_do_agent_work(self):
        self.client.force_login(self.ayse)
        for name in ("claim", "priority", "resolve", "assign"):
            with self.subTest(name=name):
                self.assertEqual(self.client.post(self.url(name)).status_code, 403)
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, "NEW")

    def test_agent_cannot_assign_to_others(self):
        self.client.force_login(self.agent)
        self.assertEqual(self.client.post(self.url("assign"), {"assignee": self.agent.pk}).status_code, 403)

    def test_changes_need_post(self):
        self.client.force_login(self.manager)
        for name in ("claim", "priority", "resolve", "assign", "reopen", "comment"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(self.url(name)).status_code, 405)

    def test_anonymous_goes_to_login(self):
        for path in (reverse("tickets:list"), reverse("tickets:new"), self.url("detail")):
            with self.subTest(path=path):
                self.assertRedirects(self.client.get(path), f"/giris/?next={path}")

    # Baştan sona akış
    def test_full_flow(self):
        self.client.force_login(self.ayse)
        self.client.post(reverse("tickets:new"), {
            "title": "VPN bağlanmıyor", "description": "Evden giremiyorum", "category": "NETWORK"})
        ticket = Ticket.objects.get(title="VPN bağlanmıyor")
        self.assertEqual(ticket.requester, self.ayse)

        self.client.force_login(self.agent)
        self.client.post(self.url("claim", ticket))
        self.client.post(self.url("priority", ticket), {"priority": "HIGH"})
        response = self.client.post(self.url("resolve", ticket), {"resolution": "Parola yenilendi"}, follow=True)
        self.assertContains(response, "Parola yenilendi")

        self.client.force_login(self.ayse)
        self.client.post(self.url("reopen", ticket))
        ticket.refresh_from_db()
        self.assertEqual((ticket.status, ticket.priority, ticket.assignee), ("IN_PROGRESS", "HIGH", self.agent))

    def test_manager_assigns(self):
        self.client.force_login(self.manager)
        self.client.post(self.url("assign"), {"assignee": self.agent.pk})
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assignee, self.agent)

    def test_rule_error_is_shown(self):
        services.claim(self.ticket.pk, self.agent)
        self.client.force_login(self.manager)
        response = self.client.post(self.url("claim"), follow=True)
        self.assertContains(response, "Bu kayıt zaten üstlenildi")

    # Notlar
    def test_internal_comment_hidden_from_requester(self):
        services.add_comment(self.ticket, self.agent, "Garantisi bitmiş", is_internal=True)
        services.add_comment(self.ticket, self.agent, "Yarın bakacağız")
        self.client.force_login(self.ayse)
        response = self.client.get(self.url("detail"))
        self.assertNotContains(response, "Garantisi bitmiş")
        self.assertContains(response, "Yarın bakacağız")
        self.client.force_login(self.agent)
        self.assertContains(self.client.get(self.url("detail")), "Garantisi bitmiş")

    def test_employee_cannot_force_internal_comment(self):
        self.client.force_login(self.ayse)
        self.client.post(self.url("comment"), {"body": "Hâlâ bozuk", "is_internal": "on"})
        self.assertFalse(self.ticket.comments.get().is_internal)

    def test_html_is_escaped(self):
        ticket = self.make(self.ayse, "<script>x</script>", "<b>kalın</b>")
        services.add_comment(ticket, self.ayse, "<img src=x>")
        self.client.force_login(self.ayse)
        response = self.client.get(self.url("detail", ticket))
        self.assertContains(response, "&lt;script&gt;")
        for raw in ("<script>x", "<b>kalın", "<img src=x>"):
            self.assertNotContains(response, raw)

    # Liste
    def test_turkish_search(self):
        self.make(self.ayse, "Bilgisayarda ısınma")
        self.client.force_login(self.agent)
        self.assertEqual(self.titles(q="yazıcı"), ["Yazıcı çalışmıyor"])
        self.assertEqual(self.titles(q="YAZICI"), ["Yazıcı çalışmıyor"])
        self.assertEqual(self.titles(q="ISINMA"), ["Bilgisayarda ısınma"])
        self.assertEqual(self.titles(q=f"#{self.ticket.pk}"), ["Yazıcı çalışmıyor"])
        self.assertEqual(self.titles(q="yokböylebirşey"), [])

    def test_late_first_resolved_last(self):
        late, done = self.make(self.ayse, "Geciken"), self.make(self.ayse, "Biten")
        Ticket.objects.filter(pk=late.pk).update(due_at=timezone.now() - timedelta(hours=1))
        services.claim(done.pk, self.agent)
        services.resolve(done.pk, "Tamam", by=self.agent)
        self.client.force_login(self.agent)
        self.assertEqual(self.titles(), ["Geciken", "Yazıcı çalışmıyor", "Biten"])

    def test_filters(self):
        mine = self.make(self.ayse, "Benim işim")
        services.claim(mine.pk, self.agent)
        services.change_priority(mine.pk, "HIGH", by=self.agent)
        self.client.force_login(self.agent)
        self.assertEqual(self.titles(status="NEW"), ["Yazıcı çalışmıyor"])
        self.assertEqual(self.titles(priority="HIGH"), ["Benim işim"])
        self.assertEqual(self.titles(mine="1"), ["Benim işim"])
        self.assertEqual(len(self.titles(status="SAÇMA", page="abc")), 2)

    def test_query_count_does_not_grow(self):
        self.client.force_login(self.agent)

        def count():
            with CaptureQueriesContext(connection, ) as queries:
                self.titles()
            return len(queries)

        before = count()
        for i in range(20):
            services.claim(self.make(self.can, f"Kayıt {i}").pk, self.agent)
        self.assertEqual(count(), before)

    # Form
    def test_device_reassigned_before_submit(self):
        device = Device.objects.create(asset_tag="IT-001", name="ThinkPad", type="LAPTOP")
        assign_device(device.pk, self.ayse, by=self.manager)
        self.client.force_login(self.ayse)
        self.assertContains(self.client.get(reverse("tickets:new")), "ThinkPad")
        return_device(device.pk, by=self.manager)
        assign_device(device.pk, self.can, by=self.manager)
        response = self.client.post(reverse("tickets:new"), {
            "title": "Ekran", "description": "Titriyor", "category": "HARDWARE", "device": device.pk})
        self.assertContains(response, "Bu cihaz artık üzerinizde görünmüyor")
        self.assertFalse(Ticket.objects.filter(title="Ekran").exists())

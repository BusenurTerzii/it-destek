from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from devices.models import Device
from devices.services import assign_device
from tickets import services
from tickets.models import Ticket
from tickets.services import TicketError


class TicketFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ayse = User.objects.create_user("ayse")
        cls.can = User.objects.create_user("can")
        cls.agent = User.objects.create_user("agent", role=User.Role.AGENT)
        cls.agent2 = User.objects.create_user("agent2", role=User.Role.AGENT)
        cls.manager = User.objects.create_user("yonetici", role=User.Role.MANAGER)

    def new_ticket(self, **fields):
        data = {"title": "Yazıcı çalışmıyor", "description": "Kâğıt sıkıştı", "category": "HARDWARE"}
        return services.create_ticket(self.ayse, **{**data, **fields})

    def resolved_ticket(self):
        ticket = self.new_ticket()
        services.claim(ticket.pk, self.agent)
        return services.resolve(ticket.pk, "Kâğıt çıkarıldı", by=self.agent)

    # Açma
    def test_new_ticket_is_medium_and_new(self):
        ticket = self.new_ticket()
        self.assertEqual((ticket.status, ticket.priority), ("NEW", "MEDIUM"))
        self.assertIsNone(ticket.assignee)
        self.assertEqual(ticket.due_at, ticket.created_at + timedelta(hours=24))

    def test_device_must_belong_to_requester(self):
        device = Device.objects.create(asset_tag="IT-001", name="ThinkPad", type="LAPTOP")
        assign_device(device.pk, self.can, by=self.manager)
        with self.assertRaises(TicketError):
            self.new_ticket(device=device)
        self.assertEqual(Ticket.objects.count(), 0)
        by_owner = services.create_ticket(self.can, "Ekran", "Titriyor", "HARDWARE", device)
        by_agent = services.create_ticket(self.agent, "Ekran", "Titriyor", "HARDWARE", device)
        self.assertEqual((by_owner.device, by_agent.device), (device, device))

    # Üstlenme ve atama
    def test_claim_starts_work(self):
        ticket = services.claim(self.new_ticket().pk, self.agent)
        self.assertEqual((ticket.status, ticket.assignee), ("IN_PROGRESS", self.agent))

    def test_second_claim_fails(self):
        ticket = self.new_ticket()
        services.claim(ticket.pk, self.agent)
        with self.assertRaisesMessage(TicketError, "Bu kayıt zaten üstlenildi"):
            services.claim(ticket.pk, self.agent2)
        ticket.refresh_from_db()
        self.assertEqual(ticket.assignee, self.agent)

    def test_assign_only_to_active_agents(self):
        ticket = self.new_ticket()
        left = User.objects.create_user("ayrilan", role=User.Role.AGENT, is_active=False)
        for person in (self.can, left):
            with self.subTest(person=person), self.assertRaises(TicketError):
                services.assign(ticket.pk, person, by=self.manager)
        ticket = services.assign(ticket.pk, self.agent2, by=self.manager)
        self.assertEqual((ticket.status, ticket.assignee), ("IN_PROGRESS", self.agent2))

    # Öncelik
    def test_priority_change_recalculates_from_sla_start(self):
        ticket = self.new_ticket()
        two_hours_ago = timezone.now() - timedelta(hours=2)
        Ticket.objects.filter(pk=ticket.pk).update(sla_started_at=two_hours_ago)
        ticket = services.change_priority(ticket.pk, "HIGH", by=self.agent)
        self.assertEqual(ticket.due_at, two_hours_ago + timedelta(hours=8))

    def test_unknown_priority_is_rejected(self):
        with self.assertRaises(TicketError):
            services.change_priority(self.new_ticket().pk, "SUPER", by=self.agent)

    # Çözme ve yeniden açma
    def test_resolve_requires_resolution(self):
        ticket = services.claim(self.new_ticket().pk, self.agent)
        for text in ("", "   "):
            with self.subTest(text=text), self.assertRaises(TicketError):
                services.resolve(ticket.pk, text, by=self.agent)
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, "IN_PROGRESS")

    def test_resolve_only_in_progress(self):
        with self.assertRaises(TicketError):
            services.resolve(self.new_ticket().pk, "Çözüldü", by=self.agent)
        with self.assertRaises(TicketError):
            services.resolve(self.resolved_ticket().pk, "Tekrar", by=self.agent)

    def test_reopen_clears_resolution_time_and_restarts_sla(self):
        ticket = self.resolved_ticket()
        self.assertIsNotNone(ticket.resolved_at)
        long_ago = timezone.now() - timedelta(days=10)
        Ticket.objects.filter(pk=ticket.pk).update(sla_started_at=long_ago, due_at=long_ago)
        ticket = services.reopen(ticket.pk, by=self.ayse)
        self.assertEqual((ticket.status, ticket.resolved_at, ticket.resolution), ("IN_PROGRESS", None, ""))
        self.assertGreater(ticket.sla_started_at, long_ago)
        self.assertEqual(ticket.due_at, ticket.sla_started_at + timedelta(hours=24))

    def test_reopen_only_resolved(self):
        with self.assertRaises(TicketError):
            services.reopen(self.new_ticket().pk, by=self.ayse)

    def test_resolved_ticket_is_locked(self):
        ticket = self.resolved_ticket()
        with self.assertRaises(TicketError):
            services.change_priority(ticket.pk, "HIGH", by=self.agent)
        with self.assertRaises(TicketError):
            services.assign(ticket.pk, self.agent2, by=self.manager)

    # Notlar ve geçmiş
    def test_employee_comment_is_never_internal(self):
        ticket = self.new_ticket()
        self.assertFalse(services.add_comment(ticket, self.ayse, "Hâlâ bozuk", is_internal=True).is_internal)
        self.assertTrue(services.add_comment(ticket, self.agent, "Garantisi bitmiş", is_internal=True).is_internal)
        with self.assertRaises(TicketError):
            services.add_comment(ticket, self.ayse, "  ")

    def test_every_change_writes_event(self):
        pk = self.new_ticket().pk
        services.claim(pk, self.agent)
        services.change_priority(pk, "HIGH", by=self.agent)
        services.assign(pk, self.agent2, by=self.manager)
        services.resolve(pk, "Kâğıt çıkarıldı", by=self.agent2)
        services.reopen(pk, by=self.ayse)
        events = Ticket.objects.get(pk=pk).events.values_list("action", "actor__username", "old_value", "new_value")
        self.assertEqual(list(events), [
            ("CLAIMED", "agent", "", "agent"),
            ("PRIORITY", "agent", "Orta", "Yüksek"),
            ("ASSIGNED", "yonetici", "agent", "agent2"),
            ("RESOLVED", "agent2", "", "Kâğıt çıkarıldı"),
            ("REOPENED", "ayse", "", ""),
        ])

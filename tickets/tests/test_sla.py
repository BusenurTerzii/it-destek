from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from tickets import sla
from tickets.models import Ticket

START = datetime(2026, 12, 30, 9, 0, tzinfo=timezone.utc)


class SlaTests(SimpleTestCase):
    def ticket(self, **fields):
        return Ticket(priority="MEDIUM", due_at=sla.due_at(START, "MEDIUM"), **fields)

    def test_hours_per_priority(self):
        self.assertEqual(sla.SLA_HOURS, {"CRITICAL": 4, "HIGH": 8, "MEDIUM": 24, "LOW": 72})
        self.assertEqual(sla.due_at(START, "HIGH"), START + timedelta(hours=8))

    def test_open_ticket_states(self):
        ticket = self.ticket()
        for hours_left, expected in ((7, "ok"), (5, "warning"), (0, "warning"), (-1, "late")):
            now = ticket.due_at - timedelta(hours=hours_left)
            with self.subTest(hours_left=hours_left):
                self.assertEqual(sla.state(ticket, now), expected)

    def test_resolved_ticket_states(self):
        due = sla.due_at(START, "MEDIUM")
        much_later = due + timedelta(days=30)
        on_time = self.ticket(status="RESOLVED", resolved_at=due)
        too_late = self.ticket(status="RESOLVED", resolved_at=due + timedelta(minutes=1))
        self.assertEqual(sla.state(on_time, much_later), "met")
        self.assertEqual(sla.state(too_late, much_later), "missed")

from datetime import timedelta
from threading import Barrier, Thread

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from accounts import demo
from accounts.models import User
from dashboard.metrics import summary
from devices.models import Device, DeviceAssignment
from devices.services import assign_device
from tickets import services, sla
from tickets.models import Ticket


def seed():
    call_command("seed_demo", verbosity=0)


@override_settings(DEMO_MODE=True)
class DemoLoginTests(TestCase):
    def test_first_visitor_gets_data_and_right_role(self):
        for role in User.Role.values:
            with self.subTest(role=role):
                response = self.client.post(f"/demo/{role.lower()}/")
                self.assertRedirects(response, reverse("tickets:list"))
                user = response.wsgi_request.user
                self.assertEqual((user.role, user.is_demo), (role, True))
        self.assertEqual(Ticket.objects.count(), 60)

    def test_buttons_only_in_demo_mode(self):
        self.assertContains(self.client.get("/giris/"), "olarak dene", count=3)
        with override_settings(DEMO_MODE=False):
            self.assertNotContains(self.client.get("/giris/"), "olarak dene")
            self.assertEqual(self.client.post("/demo/manager/").status_code, 404)

    def test_bad_requests(self):
        self.assertEqual(self.client.get("/demo/manager/").status_code, 405)
        self.assertEqual(self.client.post("/demo/patron/").status_code, 404)

    def test_demo_user_never_enters_admin(self):
        seed()
        User.objects.filter(username="demo.yonetici").update(is_staff=True, is_superuser=True)
        self.client.post("/demo/manager/")
        self.assertEqual(self.client.get("/admin/").status_code, 403)

    def test_open_demo_session_ends_when_demo_is_turned_off(self):
        self.client.post("/demo/manager/")
        self.assertEqual(self.client.get("/pano/").status_code, 200)
        with override_settings(DEMO_MODE=False):
            self.assertRedirects(self.client.get("/pano/"), "/giris/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_demo_session_is_short(self):
        self.client.post("/demo/manager/")
        self.assertLessEqual(self.client.session.get_expiry_age(), 24 * 60 * 60)

    def test_demo_accounts_have_no_password(self):
        seed()
        self.assertFalse(any(u.has_usable_password() for u in User.objects.filter(is_demo=True)))

    def test_data_refreshes_after_a_day(self):
        self.client.post("/demo/employee/")
        Ticket.objects.filter(requester__is_demo=True).first().delete()
        self.client.post("/demo/employee/")
        self.assertEqual(Ticket.objects.count(), 59)  # aynı gün: dokunulmaz
        User.objects.filter(is_demo=True).update(date_joined=timezone.now() - timedelta(hours=25))
        self.client.post("/demo/employee/")
        self.assertEqual(Ticket.objects.count(), 60)


@skipUnlessDBFeature("has_select_for_update")
class RefreshRaceTests(TransactionTestCase):
    """Gerçek kilit gerekir: yalnızca PostgreSQL'de çalışır, SQLite'ta atlanır."""

    def test_two_visitors_at_once_refresh_only_once(self):
        seed()
        User.objects.filter(is_demo=True).update(date_joined=timezone.now() - timedelta(hours=25))
        barrier, errors = Barrier(2), []

        def visit():
            try:
                barrier.wait()
                demo.refresh_if_old()
            except Exception as error:
                errors.append(error)
            finally:
                connection.close()

        threads = [Thread(target=visit) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual((Ticket.objects.count(), Device.objects.count()), (60, 25))


class SeedTests(TestCase):
    def test_seed_twice_gives_same_counts(self):
        for _ in range(2):
            seed()
            self.assertEqual(
                (User.objects.count(), Device.objects.count(), Ticket.objects.count()), (12, 25, 60))

    def test_data_is_consistent(self):
        seed()
        now = timezone.now()
        for ticket in Ticket.objects.prefetch_related("events"):
            with self.subTest(ticket=ticket):
                self.assertLess(ticket.created_at, now)
                self.assertTrue(ticket.search_text)
                self.assertEqual(ticket.status == "NEW", ticket.assignee_id is None)
                self.assertEqual(ticket.status == "RESOLVED", ticket.resolved_at is not None)
                if ticket.resolved_at:
                    self.assertTrue(ticket.created_at < ticket.resolved_at < now)
                times = [e.created_at for e in ticket.events.all()]
                self.assertTrue(all(ticket.created_at <= t <= now for t in times))
                self.assertEqual(ticket.due_at, sla.due_at(ticket.created_at, ticket.priority))
        for device in Device.objects.all():
            self.assertEqual(device.status == "ASSIGNED", device.current_assignment is not None)

    def test_dashboard_looks_alive(self):
        seed()
        result = summary()
        self.assertTrue(8 <= result["open"] <= 20)
        self.assertTrue(1 <= result["late"] <= 4)
        self.assertTrue(70 <= result["sla_percent"] <= 97)

    def test_real_data_is_untouched(self):
        seed()
        real = User.objects.create_user("gercek", password="gizli-parola-1")
        boss = User.objects.get(username="demo.yonetici")
        agent = User.objects.get(username="demo.gorevli")
        mine = Device.objects.create(asset_tag="IT-001", name="Gerçek", type="LAPTOP")
        assign_device(mine.pk, real, by=boss)
        shared = Device.objects.filter(is_demo=True, status="AVAILABLE").first()
        assign_device(shared.pk, real, by=boss)
        ticket = services.create_ticket(real, "Gerçek arıza", "x", "OTHER", shared)
        services.claim(ticket.pk, agent)

        seed()
        ticket.refresh_from_db()
        self.assertEqual((ticket.title, ticket.assignee, ticket.device), ("Gerçek arıza", agent, None))
        self.assertTrue(User.objects.get(pk=real.pk).check_password("gizli-parola-1"))
        self.assertEqual(DeviceAssignment.objects.get(device=mine).user, real)

    def test_visitor_changes_are_cleaned(self):
        seed()
        boss = User.objects.get(username="demo.yonetici")
        User.objects.filter(pk=boss.pk).update(first_name="Bozuk")
        self.client.force_login(boss)
        self.client.post(reverse("devices:new"), {
            "asset_tag": "XX-1", "name": "Ziyaretçi", "type": "OTHER", "status": "AVAILABLE"})
        self.assertTrue(Device.objects.get(asset_tag="XX-1").is_demo)
        services.create_ticket(boss, "Ziyaretçi yazısı", "x", "OTHER")
        seed()
        self.assertFalse(Device.objects.filter(asset_tag="XX-1").exists())
        self.assertFalse(Ticket.objects.filter(title="Ziyaretçi yazısı").exists())
        boss.refresh_from_db()
        self.assertNotEqual(boss.first_name, "Bozuk")

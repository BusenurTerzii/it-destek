from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from accounts.models import User
from devices.models import Device
from devices.services import assign_device, return_device
from tickets.services import create_ticket


class DeviceViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ayse = User.objects.create_user("ayse", first_name="Ayşe")
        cls.can = User.objects.create_user("can", first_name="Can")
        cls.agent = User.objects.create_user("agent", role=User.Role.AGENT)
        cls.manager = User.objects.create_user("yonetici", role=User.Role.MANAGER)
        cls.laptop = Device.objects.create(asset_tag="IT-001", name="ThinkPad T14", type="LAPTOP")
        cls.printer = Device.objects.create(asset_tag="IT-002", name="Yazıcı HP", type="PRINTER")

    def url(self, name, device=None):
        return reverse(f"devices:{name}", args=[(device or self.laptop).pk])

    def tags(self, **params):
        response = self.client.get(reverse("devices:list"), params)
        return [d.asset_tag for d in response.context["page"]]

    def form_data(self, **changes):
        return {"asset_tag": "IT-003", "name": "Dell 27", "type": "MONITOR", "serial_number": "",
                "status": "AVAILABLE", **changes}

    # Yetkiler
    def test_employee_sees_only_devices_they_hold(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.client.force_login(self.ayse)
        self.assertEqual(self.tags(), ["IT-001"])
        self.assertEqual(self.client.get(self.url("detail")).status_code, 200)
        self.assertEqual(self.client.get(self.url("detail", self.printer)).status_code, 404)

    def test_only_manager_changes_devices(self):
        for user in (self.ayse, self.agent):
            self.client.force_login(user)
            for path in (reverse("devices:new"), self.url("edit"), self.url("assign"), self.url("return")):
                with self.subTest(user=user, path=path):
                    self.assertEqual(self.client.post(path).status_code, 403)

    def test_assign_and_return_need_post(self):
        self.client.force_login(self.manager)
        for name in ("assign", "return"):
            self.assertEqual(self.client.get(self.url(name)).status_code, 405)

    def test_employee_does_not_see_previous_owner(self):
        assign_device(self.laptop.pk, self.can, by=self.manager)
        create_ticket(self.can, "Canın arızası", "x", "HARDWARE", self.laptop)
        return_device(self.laptop.pk, by=self.manager)
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        create_ticket(self.ayse, "Ayşenin arızası", "x", "HARDWARE", self.laptop)

        self.client.force_login(self.ayse)
        response = self.client.get(self.url("detail"))
        self.assertContains(response, "Ayşenin arızası")
        self.assertNotContains(response, "Canın arızası")
        self.assertNotContains(response, "Zimmet geçmişi")

        self.client.force_login(self.agent)
        response = self.client.get(self.url("detail"))
        self.assertContains(response, "Canın arızası")
        self.assertContains(response, "Zimmet geçmişi")

    # Zimmet
    def test_manager_assigns_and_takes_back(self):
        self.client.force_login(self.manager)
        self.client.post(self.url("assign"), {"user": self.ayse.pk})
        self.assertEqual(self.laptop.current_assignment.user, self.ayse)
        response = self.client.post(self.url("assign"), {"user": self.can.pk}, follow=True)
        self.assertContains(response, "Bu cihaz zimmetlenemez")
        self.client.post(self.url("return"))
        self.assertIsNone(self.laptop.current_assignment)

    # Ekleme ve düzenleme
    def test_add_device(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("devices:new"), self.form_data())
        self.assertTrue(Device.objects.filter(asset_tag="IT-003").exists())

    def test_duplicate_asset_tag_is_rejected(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("devices:new"), self.form_data(asset_tag=" it-001 "))
        self.assertContains(response, "Bu demirbaş numarası zaten kayıtlı")
        self.assertEqual(Device.objects.count(), 2)

    def test_status_cannot_be_set_to_assigned_by_hand(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("devices:new"), self.form_data(status="ASSIGNED"))
        self.assertFalse(Device.objects.filter(asset_tag="IT-003").exists())

    def test_assigned_device_keeps_status_on_edit(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.client.force_login(self.manager)
        self.client.post(self.url("edit"), self.form_data(asset_tag="IT-001", name="Yeni ad", status="RETIRED"))
        self.laptop.refresh_from_db()
        self.assertEqual((self.laptop.name, self.laptop.status), ("Yeni ad", "ASSIGNED"))

    # Liste
    def test_search_and_filters(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.client.force_login(self.agent)
        self.assertEqual(self.tags(q="YAZICI"), ["IT-002"])
        self.assertEqual(self.tags(q="it-001"), ["IT-001"])
        self.assertEqual(self.tags(status="ASSIGNED"), ["IT-001"])
        self.assertEqual(self.tags(type="PRINTER"), ["IT-002"])
        self.assertContains(self.client.get(reverse("devices:list")), "Ayşe")

    def test_query_count_does_not_grow(self):
        self.client.force_login(self.agent)

        def count():
            with CaptureQueriesContext(connection) as queries:
                self.tags()
            return len(queries)

        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        before = count()
        for i in range(10, 20):
            device = Device.objects.create(asset_tag=f"IT-0{i}", name="Ekran", type="MONITOR")
            assign_device(device.pk, self.can, by=self.manager)
        self.assertEqual(count(), before)

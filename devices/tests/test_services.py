from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import User
from devices.models import Device, DeviceAssignment
from devices.services import DeviceError, assign_device, devices_of, return_device


class AssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user("yonetici", role=User.Role.MANAGER)
        cls.ayse = User.objects.create_user("ayse")
        cls.can = User.objects.create_user("can")
        cls.laptop = Device.objects.create(asset_tag="IT-001", name="ThinkPad T14", type=Device.Type.LAPTOP)

    def open_count(self):
        return self.laptop.assignments.filter(returned_at__isnull=True).count()

    def test_assign_sets_status_and_history(self):
        assignment = assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, Device.Status.ASSIGNED)
        self.assertEqual(self.laptop.current_assignment, assignment)
        self.assertEqual((assignment.user, assignment.assigned_by), (self.ayse, self.manager))

    def test_cannot_assign_twice(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        with self.assertRaises(DeviceError):
            assign_device(self.laptop.pk, self.can, by=self.manager)
        self.assertEqual(self.open_count(), 1)
        self.assertEqual(self.laptop.current_assignment.user, self.ayse)

    def test_cannot_assign_in_repair_or_retired(self):
        for status in (Device.Status.IN_REPAIR, Device.Status.RETIRED):
            Device.objects.filter(pk=self.laptop.pk).update(status=status)
            with self.subTest(status=status), self.assertRaises(DeviceError):
                assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.assertEqual(self.open_count(), 0)

    def test_cannot_assign_to_inactive_user(self):
        left = User.objects.create_user("ayrilan", is_active=False)
        with self.assertRaises(DeviceError):
            assign_device(self.laptop.pk, left, by=self.manager)

    def test_return_makes_available_and_keeps_history(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        returned = return_device(self.laptop.pk, by=self.manager)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.status, Device.Status.AVAILABLE)
        self.assertIsNotNone(returned.returned_at)
        self.assertEqual(returned.returned_to, self.manager)
        self.assertIsNone(self.laptop.current_assignment)

        assign_device(self.laptop.pk, self.can, by=self.manager)
        self.assertEqual(self.laptop.assignments.count(), 2)

    def test_cannot_return_unassigned_device(self):
        with self.assertRaises(DeviceError):
            return_device(self.laptop.pk, by=self.manager)

    def test_devices_of_lists_only_current_devices(self):
        assign_device(self.laptop.pk, self.ayse, by=self.manager)
        self.assertEqual(list(devices_of(self.ayse)), [self.laptop])
        self.assertEqual(list(devices_of(self.can)), [])
        return_device(self.laptop.pk, by=self.manager)
        assign_device(self.laptop.pk, self.can, by=self.manager)
        self.assertEqual(list(devices_of(self.ayse)), [])

    def test_db_rejects_two_open_assignments(self):
        fields = {"device": self.laptop, "assigned_by": self.manager}
        DeviceAssignment.objects.create(user=self.ayse, **fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            DeviceAssignment.objects.create(user=self.can, **fields)

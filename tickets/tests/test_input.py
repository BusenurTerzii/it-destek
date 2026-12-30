"""Tarayıcı dışından gelen bozuk veya çok uzun girdiler sayfayı çökertmemeli."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from tickets import services


class BadInputTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.agent = User.objects.create_user("gorevli", role=User.Role.AGENT)
        cls.ticket = services.create_ticket(cls.agent, "Yazıcı", "Çalışmıyor", "OTHER")
        services.claim(cls.ticket.pk, cls.agent)

    def setUp(self):
        self.client.force_login(self.agent)

    def test_search_with_null_character(self):
        self.assertContains(self.client.get("/", {"q": "yaz\x00ıcı"}), "Yazıcı")
        self.assertEqual(self.client.get("/cihazlar/", {"q": "\x00"}).status_code, 200)

    def test_null_character_in_texts(self):
        self.client.post(reverse("tickets:comment", args=[self.ticket.pk]), {"body": "not\x00 bir"})
        self.client.post(reverse("tickets:resolve", args=[self.ticket.pk]), {"resolution": "çözüm\x00"})
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.comments.get().body, "not bir")
        self.assertEqual(self.ticket.resolution, "çözüm")

    def test_too_long_texts_are_rejected(self):
        for name, field in (("comment", "body"), ("resolve", "resolution")):
            response = self.client.post(
                reverse(f"tickets:{name}", args=[self.ticket.pk]), {field: "a" * 5001}, follow=True)
            self.assertContains(response, "en fazla 5000 karakter")
        self.ticket.refresh_from_db()
        self.assertEqual((self.ticket.comments.count(), self.ticket.status), (0, "IN_PROGRESS"))

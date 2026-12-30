from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase

from .models import User
from .permissions import agent_required, manager_required


class RoleTests(SimpleTestCase):
    def test_manager_is_also_agent(self):
        manager = User(role=User.Role.MANAGER)
        self.assertTrue(manager.is_agent)
        self.assertTrue(manager.is_manager)

    def test_agent_is_not_manager(self):
        agent = User(role=User.Role.AGENT)
        self.assertTrue(agent.is_agent)
        self.assertFalse(agent.is_manager)

    def test_new_user_is_plain_employee(self):
        employee = User()
        self.assertFalse(employee.is_agent)
        self.assertFalse(employee.is_manager)


class PermissionTests(SimpleTestCase):
    def call(self, decorator, user):
        request = RequestFactory().get("/")
        request.user = user
        return decorator(lambda r: HttpResponse("tamam"))(request)

    def test_employee_is_rejected(self):
        for decorator in (agent_required, manager_required):
            with self.assertRaises(PermissionDenied):
                self.call(decorator, User(role=User.Role.EMPLOYEE))

    def test_agent_passes_only_agent_check(self):
        agent = User(role=User.Role.AGENT)
        self.assertEqual(self.call(agent_required, agent).status_code, 200)
        with self.assertRaises(PermissionDenied):
            self.call(manager_required, agent)

    def test_anonymous_goes_to_login(self):
        response = self.call(manager_required, AnonymousUser())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/giris/"))


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("ayse", password="dogru-parola-1", first_name="Ayşe")

    def test_anonymous_redirected_to_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/giris/"))

    def test_login_works(self):
        response = self.client.post(
            "/giris/", {"username": "ayse", "password": "dogru-parola-1"}, follow=True
        )
        self.assertContains(response, "Ayşe")

    def test_wrong_password_shows_error(self):
        response = self.client.post("/giris/", {"username": "ayse", "password": "yanlis"})
        self.assertContains(response, "Kullanıcı adı veya parola hatalı")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_only_with_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/cikis/").status_code, 405)
        self.assertRedirects(self.client.post("/cikis/"), "/giris/")

    def test_users_cannot_be_deleted_in_admin(self):
        self.client.force_login(User.objects.create_superuser("site", password="x"))
        self.assertEqual(self.client.get(f"/admin/accounts/user/{self.user.pk}/change/").status_code, 200)
        self.assertEqual(self.client.get(f"/admin/accounts/user/{self.user.pk}/delete/").status_code, 403)

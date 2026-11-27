from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_admin, make_broker, make_user

from .models import User
from .services import anonymize_person


class SignupTests(TestCase):
    def test_signup_creates_client(self):
        data = {"first_name": "Maria", "last_name": "Lima", "email": "maria@teste.com", "phone": "(19) 99999-1111",
                "whatsapp": "", "password1": "Casa!Nova2026", "password2": "Casa!Nova2026", "consent": "on",
                "website": ""}
        response = self.client.post(reverse("accounts:signup"), data)
        self.assertRedirects(response, reverse("clients:dashboard"))
        user = User.objects.get(email="maria@teste.com")
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertTrue(user.check_password("Casa!Nova2026"))
        self.assertNotEqual(user.password, "Casa!Nova2026")  # senha protegida por hash
        self.assertTrue(Client.objects.filter(user=user).exists())

    def test_signup_requires_consent(self):
        data = {"first_name": "João", "email": "joao@teste.com", "phone": "(19) 99999-1111",
                "password1": "Casa!Nova2026", "password2": "Casa!Nova2026"}
        response = self.client.post(reverse("accounts:signup"), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="joao@teste.com").exists())

    def test_honeypot_blocks_bots(self):
        data = {"first_name": "Bot", "email": "bot@teste.com", "phone": "(19) 99999-1111", "consent": "on",
                "password1": "Casa!Nova2026", "password2": "Casa!Nova2026", "website": "http://spam"}
        self.client.post(reverse("accounts:signup"), data)
        self.assertFalse(User.objects.filter(email="bot@teste.com").exists())


class AccessTests(TestCase):
    def test_role_redirects(self):
        broker = make_broker()
        self.client.force_login(broker.user)
        self.assertRedirects(self.client.get(reverse("accounts:redirect")), reverse("panel_reports:dashboard"))
        client_user = make_user()
        self.client.force_login(client_user)
        self.assertRedirects(self.client.get(reverse("accounts:redirect")), reverse("clients:dashboard"))

    def test_client_cannot_open_panel(self):
        self.client.force_login(make_user())
        response = self.client.get(reverse("panel_properties:list"))
        self.assertRedirects(response, reverse("clients:dashboard"))

    def test_broker_cannot_open_admin_only_pages(self):
        self.client.force_login(make_broker().user)
        self.assertEqual(self.client.get(reverse("panel_accounts:users")).status_code, 403)
        self.assertEqual(self.client.get(reverse("panel_core:settings")).status_code, 403)

    def test_admin_can_open_admin_pages(self):
        self.client.force_login(make_admin())
        for name in ("panel_accounts:users", "panel_core:settings", "panel_core:activity_log",
                     "panel_reports:reports", "panel_brokers:list"):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)


class PrivacyTests(TestCase):
    def test_anonymize(self):
        user = make_user(email="titular@teste.com")
        client = Client.objects.create(user=user, name="Titular", email=user.email, phone="19999990000")
        summary = anonymize_person(user.email, user)
        client.refresh_from_db()
        user.refresh_from_db()
        self.assertTrue(client.is_anonymized)
        self.assertNotEqual(client.email, "titular@teste.com")
        self.assertFalse(user.is_active)
        self.assertEqual(summary["retencao_legal"], 0)

    def test_export_data(self):
        user = make_user()
        self.client.force_login(user)
        response = self.client.get(reverse("clients:export_data"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(user.email, response.content.decode())

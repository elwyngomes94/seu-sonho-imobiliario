from django.test import TestCase
from django.urls import reverse

from apps.core.testing import make_admin, make_broker, make_property

from .services import charts, kpis


class DashboardTests(TestCase):
    def test_kpis(self):
        make_property()
        data = kpis()
        self.assertEqual(data["published"], 1)
        self.assertEqual(len(charts()["months"]), 12)

    def test_dashboard_admin_and_broker(self):
        broker = make_broker()
        make_property(broker=broker)
        self.client.force_login(make_admin())
        self.assertEqual(self.client.get(reverse("panel_reports:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel_reports:dashboard_data")).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel_reports:export", args=["corretores"])).status_code, 200)
        self.client.force_login(broker.user)
        self.assertEqual(self.client.get(reverse("panel_reports:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("panel_reports:reports")).status_code, 403)

    def test_panel_pages_render(self):
        self.client.force_login(make_admin())
        p = make_property()
        for url in [reverse(n) for n in (
            "panel_properties:list", "panel_properties:create", "panel_properties:owners", "panel_properties:features",
            "panel_brokers:list", "panel_brokers:create", "panel_brokers:timeoff", "panel_clients:list",
            "panel_clients:create", "panel_appointments:calendar", "panel_appointments:list",
            "panel_appointments:create", "panel_leads:contacts", "panel_leads:sell_list", "panel_leads:buy_list",
            "panel_crm:pipeline", "panel_crm:create", "panel_proposals:list", "panel_proposals:create",
            "panel_notifications:list", "panel_notifications:outbound", "panel_accounts:deletion_requests",
            "panel_core:testimonials")] + [reverse("panel_properties:detail", args=[p.pk]),
                                           reverse("panel_properties:edit", args=[p.pk])]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

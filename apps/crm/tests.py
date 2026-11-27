from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_broker

from .models import Opportunity
from .services import advance, funnel_summary, move_to_stage


class FunnelTests(TestCase):
    def setUp(self):
        self.client_obj = Client.objects.create(name="Lead", email="lead@teste.com")

    def test_advance_never_goes_back(self):
        advance(self.client_obj, "visit_done")
        opp = advance(self.client_obj, "first_contact")
        self.assertEqual(opp.stage, "visit_done")

    def test_move_records_history(self):
        opp = Opportunity.objects.create(client=self.client_obj)
        move_to_stage(opp, "won")
        self.assertIsNotNone(opp.closed_at)
        self.assertTrue(self.client_obj.interactions.filter(description__contains="Venda concluída").exists())

    def test_summary(self):
        Opportunity.objects.create(client=self.client_obj, stage="won")
        Opportunity.objects.create(client=self.client_obj, stage="lost")
        s = funnel_summary()
        self.assertEqual(s["conversion_rate"], 50.0)

    def test_kanban_move_ajax(self):
        broker = make_broker()
        opp = Opportunity.objects.create(client=self.client_obj, broker=broker)
        self.client.force_login(broker.user)
        r = self.client.post(reverse("panel_crm:move", args=[opp.pk]), {"stage": "interested"},
                             HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.json()["stage"], "interested")
        self.assertEqual(self.client.get(reverse("panel_crm:pipeline")).status_code, 200)

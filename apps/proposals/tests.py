from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from apps.clients.models import Client
from apps.core.testing import make_admin, make_property
from apps.crm.models import Opportunity
from apps.properties.models import Property

from . import services
from .models import Proposal


class ProposalTests(TestCase):
    def setUp(self):
        self.prop = make_property(price=Decimal("500000"))
        self.buyer = Client.objects.create(name="Comprador", email="b@teste.com")
        self.other = Client.objects.create(name="Outro", email="o@teste.com")

    def new(self, client, value):
        return services.create_proposal(Proposal(property=self.prop, client=client, offered_value=Decimal(value)))

    def test_flow(self):
        p1 = self.new(self.buyer, "450000")
        p2 = self.new(self.other, "440000")
        self.assertRegex(p1.code, r"^PRO-\d{4}-\d{5}$")
        self.assertEqual(p1.listed_value, Decimal("500000"))
        self.assertEqual(p1.discount_pct, Decimal("10.0"))
        services.counter_offer(p1, value=Decimal("480000"), side="owner")
        self.assertEqual(p1.current_value, Decimal("480000"))
        services.change_status(p1, Proposal.Status.ACCEPTED)
        self.prop.refresh_from_db()
        p2.refresh_from_db()
        self.assertEqual(self.prop.status, Property.Status.RESERVED)
        self.assertEqual(p2.status, Proposal.Status.REFUSED)
        self.assertEqual(Opportunity.objects.get(pk=p1.opportunity_id).stage, Opportunity.Stage.WON)
        self.assertEqual(p1.events.count(), 3)

    def test_panel_create(self):
        self.client.force_login(make_admin())
        response = self.client.post(reverse("panel_proposals:create"), {
            "property": self.prop.pk, "client": self.buyer.pk, "kind": "compra", "offered_value": "470000",
            "listed_value": "", "payment_method": "À vista", "conditions": "",
        })
        proposal = Proposal.objects.get()
        self.assertRedirects(response, reverse("panel_proposals:detail", args=[proposal.pk]))

import shutil
import tempfile
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.testing import image_file, make_admin, make_property
from apps.properties.models import Feature, Property

from . import services
from .matching import matching_intents, matching_properties, score
from .models import BuyIntent, PropertyMatch, SellRequest

TMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class SellFlowTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def post_form(self):
        return self.client.post(reverse("website:sell"), {
            "name": "Proprietário Teste", "phone": "(19) 99999-0000", "whatsapp": "", "email": "dono@teste.com",
            "property_type": "casa", "purpose": "venda", "address": "Rua X, 1", "city": "Campinas", "state": "SP",
            "neighborhood": "Centro", "zipcode": "13000-000", "desired_price": "800000", "area": "200",
            "bedrooms": "3", "bathrooms": "2", "parking_spaces": "2", "description": "Ótima casa",
            "photos": [image_file("1.jpg"), image_file("2.jpg")], "consent": "on", "website": "",
        })

    def test_protocol_and_conversion(self):
        response = self.post_form()
        req = SellRequest.objects.get()
        self.assertRegex(req.protocol, r"^VEN-\d{4}-\d{6}$")
        self.assertRedirects(response, reverse("website:sell_success", args=[req.protocol]))
        self.assertEqual(req.photos.count(), 2)
        self.assertEqual(req.events.count(), 1)
        self.assertIsNotNone(req.client)
        prop = services.convert_to_property(req, make_admin())
        req.refresh_from_db()
        self.assertEqual(req.status, SellRequest.Status.CAPTURED)
        self.assertEqual(prop.photos.count(), 2)
        self.assertEqual(prop.status, Property.Status.DRAFT)
        self.assertEqual(prop.owner.email, "dono@teste.com")
        self.assertEqual(services.convert_to_property(req), prop)  # idempotente

    def test_admin_converts_from_panel(self):
        self.post_form()
        req = SellRequest.objects.get()
        self.client.force_login(make_admin())
        response = self.client.post(reverse("panel_leads:sell_convert", args=[req.pk]))
        req.refresh_from_db()
        self.assertRedirects(response, reverse("panel_properties:edit", args=[req.converted_property.pk]))


class MatchingTests(TestCase):
    def setUp(self):
        self.pool = Feature.objects.create(name="Piscina coletiva")
        self.prop = make_property(price=Decimal("600000"), bedrooms=3, parking_spaces=2, neighborhood="Cambuí")
        self.prop.features.add(self.pool)

    def intent(self, **kw):
        data = dict(name="Comprador", phone="19999990000", email="c@teste.com", city="Campinas",
                    neighborhoods="Cambuí, Taquaral", property_type="apartamento", min_price=Decimal("400000"),
                    max_price=Decimal("700000"), bedrooms=2, parking_spaces=1)
        data.update(kw)
        return BuyIntent.objects.create(**data)

    def test_high_score(self):
        i = self.intent()
        i.features.add(self.pool)
        m = score(i, self.prop)
        self.assertGreaterEqual(m.score, 90)
        self.assertIn(self.prop, [x.property for x in matching_properties(i)])

    def test_eliminatory(self):
        self.assertIsNone(score(self.intent(city="Valinhos"), self.prop))
        self.assertIsNone(score(self.intent(max_price=Decimal("400000")), self.prop))
        self.assertIsNone(score(self.intent(purpose="aluguel"), self.prop))

    def test_price_tolerance(self):
        m = score(self.intent(max_price=Decimal("560000")), self.prop)  # 7% acima do teto
        self.assertIsNotNone(m)

    def test_new_property_notifies(self):
        i = self.intent()
        self.assertTrue(matching_intents(self.prop))
        from apps.leads.matching import notify_matches_for_property

        self.assertEqual(notify_matches_for_property(self.prop), 1)
        self.assertTrue(PropertyMatch.objects.filter(intent=i, property=self.prop).exists())
        self.assertEqual(notify_matches_for_property(self.prop), 0)

    def test_buy_form_shows_matches(self):
        response = self.client.post(reverse("website:buy"), {
            "name": "Maria", "phone": "(19) 99999-2222", "email": "maria@teste.com", "purpose": "venda",
            "city": "Campinas", "neighborhoods": "Cambuí", "property_type": "", "min_price": "", "max_price": "700000",
            "bedrooms": "2", "parking_spaces": "1", "timeframe": "3m", "consent": "on", "website": "",
        }, follow=True)
        self.assertContains(response, self.prop.code)
        self.assertRegex(BuyIntent.objects.get(email="maria@teste.com").protocol, r"^COM-\d{4}-\d{6}$")


class ContactTests(TestCase):
    def test_info_request_on_property(self):
        prop = make_property()
        response = self.client.post(prop.get_absolute_url(), {
            "name": "Interessado", "email": "i@teste.com", "phone": "(19) 99999-3333", "message": "Quero saber mais",
            "consent": "on", "website": "",
        })
        self.assertEqual(response.status_code, 302)
        from apps.clients.models import Client

        c = Client.objects.get(email="i@teste.com")
        self.assertEqual(c.broker, prop.broker)
        self.assertTrue(c.interactions.exists())

import shutil
import tempfile
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from apps.core.testing import image_file, make_admin, make_broker, make_property

from .filters import PropertyFilter
from .models import Property, PropertyPhoto

TMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class PropertyModelTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def test_code_and_slug(self):
        p = make_property()
        self.assertRegex(p.code, r"^SSI\d{5}$")
        self.assertIn(p.code.lower(), p.slug)
        self.assertIn("campinas", p.slug)
        self.assertIsNotNone(p.published_at)

    def test_photo_optimization_and_cover(self):
        p = make_property()
        ph1 = PropertyPhoto.objects.create(property=p, image=image_file(size=(3000, 2000)), is_cover=True)
        ph2 = PropertyPhoto.objects.create(property=p, image=image_file(), is_cover=True)
        ph1.refresh_from_db()
        self.assertFalse(ph1.is_cover)
        self.assertTrue(ph2.thumbnail)
        self.assertLessEqual(max(ph1.image.width, ph1.image.height), 2400)
        self.assertEqual(p.cover, ph2)


class SearchTests(TestCase):
    def setUp(self):
        broker = make_broker()
        self.a = make_property(broker=broker, price=Decimal("400000"), bedrooms=2, has_pool=False)
        self.b = make_property(broker=broker, price=Decimal("900000"), bedrooms=4, has_pool=True,
                               neighborhood="Taquaral")
        self.c = make_property(broker=broker, purpose="aluguel", price=Decimal("3000"), bedrooms=2)
        self.draft = make_property(broker=broker, status=Property.Status.DRAFT)

    def run_filter(self, **params):
        return list(PropertyFilter(params, queryset=Property.objects.public()).qs)

    def test_filters(self):
        self.assertEqual(set(self.run_filter(finalidade="venda")), {self.a, self.b})
        self.assertEqual(self.run_filter(quartos="3"), [self.b])
        self.assertEqual(self.run_filter(piscina="1"), [self.b])
        self.assertEqual(self.run_filter(bairro="taquaral"), [self.b])
        self.assertEqual(self.run_filter(q=self.a.code), [self.a])
        self.assertNotIn(self.draft, self.run_filter())

    def test_ordering(self):
        result = self.run_filter(finalidade="venda", ordenar="menor_preco")
        self.assertEqual(result, [self.a, self.b])
        result = self.run_filter(finalidade="venda", ordenar="maior_preco")
        self.assertEqual(result, [self.b, self.a])

    def test_search_page(self):
        response = self.client.get(reverse("website:search"), {"finalidade": "venda"})
        self.assertContains(response, self.a.code)
        self.assertNotContains(response, self.draft.code)


class DetailTests(TestCase):
    def test_public_detail_and_views(self):
        p = make_property()
        response = self.client.get(p.get_absolute_url())
        self.assertContains(response, p.title)
        self.assertContains(response, "application/ld+json")
        self.client.get(p.get_absolute_url())
        p.refresh_from_db()
        self.assertEqual(p.views_count, 1)  # uma visualização por sessão/dia

    def test_draft_hidden(self):
        p = make_property(status=Property.Status.DRAFT)
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 410)

    def test_short_link(self):
        p = make_property()
        self.assertRedirects(self.client.get(f"/i/{p.code}/"), p.get_absolute_url())

    def test_qrcode(self):
        try:
            import qrcode  # noqa: F401
        except ImportError:
            self.skipTest("qrcode não instalado")
        p = make_property()
        response = self.client.get(reverse("website:property_qr", args=[p.code]))
        self.assertEqual(response["Content-Type"], "image/png")


class PanelPermissionTests(TestCase):
    def test_broker_sees_only_own(self):
        b1, b2 = make_broker(), make_broker()
        mine, other = make_property(broker=b1), make_property(broker=b2)
        self.client.force_login(b1.user)
        response = self.client.get(reverse("panel_properties:list"))
        self.assertContains(response, mine.code)
        self.assertNotContains(response, other.code)
        self.assertEqual(self.client.get(reverse("panel_properties:edit", args=[other.pk])).status_code, 404)

    def test_broker_needs_approval_to_publish(self):
        b = make_broker(can_publish_properties=False)
        p = make_property(broker=b, status=Property.Status.DRAFT)
        self.client.force_login(b.user)
        self.client.post(reverse("panel_properties:status", args=[p.pk]), {"status": "published"})
        p.refresh_from_db()
        self.assertEqual(p.status, Property.Status.DRAFT)
        self.client.post(reverse("panel_properties:status", args=[p.pk]), {"status": "pending"})
        p.refresh_from_db()
        self.assertEqual(p.status, Property.Status.PENDING)

    @override_settings(MEDIA_ROOT=TMP_MEDIA)
    def test_admin_creates_property_with_photos(self):
        admin = make_admin()
        broker = make_broker()
        self.client.force_login(admin)
        data = {
            "title": "Casa nova", "property_type": "casa", "purpose": "venda", "price": "750000", "zipcode": "13000-000",
            "address": "Rua B", "number": "1", "neighborhood": "Centro", "city": "Campinas", "state": "sp",
            "total_area": "250", "built_area": "180", "bedrooms": "3", "suites": "1", "bathrooms": "2",
            "parking_spaces": "2", "description": "Linda casa", "broker": broker.pk, "status": "published",
            "new_photos": [image_file("a.jpg"), image_file("b.jpg")],
        }
        response = self.client.post(reverse("panel_properties:create"), data)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        p = Property.objects.get(title="Casa nova")
        self.assertEqual(p.state, "SP")
        self.assertEqual(p.photos.count(), 2)
        self.assertTrue(p.photos.filter(is_cover=True).exists())

    def test_api_lists_only_public(self):
        pub = make_property()
        draft = make_property(status=Property.Status.DRAFT)
        data = self.client.get("/api/v1/imoveis/").json()
        codes = [r["code"] for r in data["results"]]
        self.assertIn(pub.code, codes)
        self.assertNotIn(draft.code, codes)
        self.assertEqual(self.client.get(f"/api/v1/imoveis/{draft.code}/").status_code, 404)

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, SimpleTestCase, TestCase

from .templatetags.ssi import area, brl, whatsapp_url
from .testing import image_file
from .utils import safe_next
from .validators import validate_document_file, validate_image_file, validate_phone


class ValidatorTests(SimpleTestCase):
    def test_image_ok(self):
        validate_image_file(image_file())

    def test_fake_image_rejected(self):
        fake = SimpleUploadedFile("virus.jpg", b"MZ\x90\x00 executavel", content_type="image/jpeg")
        with self.assertRaises(ValidationError):
            validate_image_file(fake)

    def test_bad_extension_rejected(self):
        with self.assertRaises(ValidationError):
            validate_document_file(SimpleUploadedFile("script.exe", b"MZ"))

    def test_phone(self):
        validate_phone("(19) 99999-0000")
        with self.assertRaises(ValidationError):
            validate_phone("123")


class FilterTests(SimpleTestCase):
    def test_brl(self):
        self.assertEqual(brl(1250000), "R$ 1.250.000")
        self.assertEqual(brl("1500.5", 2), "R$ 1.500,50")
        self.assertEqual(brl(None), "Sob consulta")

    def test_area(self):
        self.assertEqual(area(90), "90 m²")

    def test_whatsapp_url(self):
        self.assertEqual(whatsapp_url("(19) 99999-0000"), "https://wa.me/5519999990000")


class SafeNextTests(SimpleTestCase):
    def test_blocks_external(self):
        rf = RequestFactory()
        self.assertEqual(safe_next(rf.post("/", {"next": "https://malicioso.com"}), "/ok/"), "/ok/")
        self.assertEqual(safe_next(rf.post("/", {"next": "/painel/"}), "/ok/"), "/painel/")


class SmokeTests(TestCase):
    def test_public_pages(self):
        for url in ["/", "/imoveis/", "/corretores/", "/sobre/", "/contato/", "/quero-vender-meu-imovel/",
                    "/quero-comprar-meu-imovel/", "/politica-de-privacidade/", "/termos-de-uso/", "/comparar/",
                    "/robots.txt", "/sitemap.xml", "/conta/entrar/", "/conta/cadastro/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_panel_requires_login(self):
        response = self.client.get("/painel/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/conta/entrar/", response["Location"])

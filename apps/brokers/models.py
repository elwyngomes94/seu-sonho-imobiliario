from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from apps.core.images import process_photo, unique_upload_path
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_image_file


def broker_photo_path(instance, filename):
    return unique_upload_path("brokers", filename)


class BrokerQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class Broker(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, verbose_name="acesso ao sistema", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="broker_profile")
    full_name = models.CharField("nome completo", max_length=150)
    slug = models.SlugField("endereço da página", max_length=170, unique=True, blank=True)
    photo = models.ImageField("fotografia", upload_to=broker_photo_path, blank=True, validators=[validate_image_file])
    creci = models.CharField("CRECI", max_length=30, unique=True)
    phone = models.CharField("telefone", max_length=20)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    email = models.EmailField("e-mail")
    bio = models.TextField("biografia profissional", blank=True)
    specialties = models.CharField("especialidades", max_length=255, blank=True,
                                   help_text="Separadas por vírgula. Ex.: Alto padrão, Lançamentos, Locação")
    region = models.CharField("região de atuação", max_length=255, blank=True)
    is_active = models.BooleanField("ativo", default=True)
    can_create_properties = models.BooleanField("pode cadastrar imóveis", default=True)
    can_publish_properties = models.BooleanField("pode publicar sem aprovação", default=False)
    show_on_website = models.BooleanField("exibir no site", default=True)
    order = models.PositiveIntegerField("ordem de exibição", default=0)

    objects = BrokerQuerySet.as_manager()

    class Meta:
        verbose_name = "corretor"
        verbose_name_plural = "corretores"
        ordering = ["order", "full_name"]

    def __str__(self) -> str:
        return self.full_name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.full_name)[:150] or "corretor"
            slug, n = base, 2
            while Broker.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        process_photo(self, "photo", None)
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("website:broker_detail", kwargs={"slug": self.slug})

    @property
    def specialties_list(self) -> list[str]:
        return [s.strip() for s in self.specialties.split(",") if s.strip()]

    @property
    def whatsapp_number(self) -> str:
        return self.whatsapp or self.phone

    @property
    def first_name(self) -> str:
        return self.full_name.split()[0] if self.full_name else ""


class BrokerTimeOff(models.Model):
    """Período em que o corretor não atende visitas (férias, compromissos)."""

    broker = models.ForeignKey(Broker, on_delete=models.CASCADE, related_name="time_off", verbose_name="corretor")
    start = models.DateTimeField("início")
    end = models.DateTimeField("fim")
    reason = models.CharField("motivo", max_length=120, blank=True)

    class Meta:
        verbose_name = "indisponibilidade do corretor"
        verbose_name_plural = "indisponibilidades dos corretores"
        ordering = ["-start"]

    def __str__(self) -> str:
        return f"{self.broker} — {self.start:%d/%m %H:%M} a {self.end:%d/%m %H:%M}"

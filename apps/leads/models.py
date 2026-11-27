import builtins
from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.images import process_photo, unique_upload_path
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_image_file
from apps.properties.models import PropertyType, Purpose


def _protocol(prefix: str, pk: int, created_at=None) -> str:
    year = (created_at or timezone.now()).year
    return f"{prefix}-{year}-{pk:06d}"


class ContactRequest(TimeStampedModel):
    """Pedido de informações (página do imóvel, contato geral, WhatsApp)."""

    class Kind(models.TextChoices):
        INFO = "info", "Solicitar informações"
        CONTACT = "contact", "Fale conosco"
        WHATSAPP = "whatsapp", "Clique no WhatsApp"

    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.INFO)
    property = models.ForeignKey("properties.Property", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="contact_requests", verbose_name="imóvel")
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="contact_requests")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="contact_requests", verbose_name="corretor")
    name = models.CharField("nome", max_length=150)
    email = models.EmailField("e-mail", blank=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    message = models.TextField("mensagem", blank=True)
    handled = models.BooleanField("atendido", default=False)

    class Meta:
        verbose_name = "pedido de contato"
        verbose_name_plural = "pedidos de contato"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} — {self.get_kind_display()}"


# ------------------------------------------------------------------------- Quero vender
class SellRequest(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = "new", "Nova solicitação"
        ANALYSIS = "analysis", "Em análise"
        AWAITING_CONTACT = "awaiting_contact", "Aguardando contato"
        EVALUATION = "evaluation", "Visita de avaliação agendada"
        NEGOTIATING = "negotiating", "Em negociação"
        CAPTURED = "captured", "Captado"
        REFUSED = "refused", "Recusado"

    protocol = models.CharField("protocolo", max_length=20, unique=True, null=True, blank=True, editable=False)
    name = models.CharField("nome completo", max_length=150)
    phone = models.CharField("telefone", max_length=20)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    email = models.EmailField("e-mail")
    property_type = models.CharField("tipo de imóvel", max_length=20, choices=PropertyType.choices)
    purpose = models.CharField("finalidade pretendida", max_length=10, choices=Purpose.choices)
    address = models.CharField("endereço", max_length=200)
    city = models.CharField("cidade", max_length=100)
    state = models.CharField("UF", max_length=2, blank=True)
    neighborhood = models.CharField("bairro", max_length=100)
    zipcode = models.CharField("CEP", max_length=9, blank=True)
    desired_price = models.DecimalField("valor pretendido (R$)", max_digits=14, decimal_places=2, null=True,
                                        blank=True)
    area = models.DecimalField("área do imóvel (m²)", max_digits=10, decimal_places=2, null=True, blank=True)
    bedrooms = models.PositiveSmallIntegerField("quartos", default=0)
    bathrooms = models.PositiveSmallIntegerField("banheiros", default=0)
    parking_spaces = models.PositiveSmallIntegerField("vagas", default=0)
    description = models.TextField("descrição", blank=True)
    status = models.CharField("status", max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="sell_requests", verbose_name="corretor encaminhado")
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="sell_requests")
    converted_property = models.OneToOneField("properties.Property", null=True, blank=True,
                                              on_delete=models.SET_NULL, related_name="origin_sell_request",
                                              verbose_name="imóvel cadastrado")
    evaluation_at = models.DateTimeField("avaliação agendada para", null=True, blank=True)
    consent_at = models.DateTimeField("consentimento LGPD em", null=True, blank=True)

    class Meta:
        verbose_name = "solicitação de captação (quero vender)"
        verbose_name_plural = "solicitações de captação (quero vender)"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.protocol} — {self.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.protocol:
            self.protocol = _protocol("VEN", self.pk, self.created_at)
            SellRequest.objects.filter(pk=self.pk).update(protocol=self.protocol)


def sell_photo_path(instance, filename):
    return unique_upload_path(f"sell_requests/{instance.request_id}", filename)


class SellRequestPhoto(models.Model):
    request = models.ForeignKey(SellRequest, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("foto", upload_to=sell_photo_path, validators=[validate_image_file])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "foto enviada"
        verbose_name_plural = "fotos enviadas"

    def save(self, *args, **kwargs):
        process_photo(self, "image", None)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Foto {self.pk} — {self.request_id}"


class SellRequestEvent(models.Model):
    """Histórico de atendimento da captação."""

    request = models.ForeignKey(SellRequest, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=20, choices=SellRequest.Status.choices)
    note = models.TextField("observação", blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_status_display()} — {self.created_at:%d/%m/%Y %H:%M}"


# ------------------------------------------------------------------------- Quero comprar
class BuyIntent(TimeStampedModel):
    class Timeframe(models.TextChoices):
        NOW = "now", "Imediato"
        M3 = "3m", "Até 3 meses"
        M6 = "6m", "De 3 a 6 meses"
        M12 = "12m", "De 6 a 12 meses"
        LATER = "later", "Mais de 12 meses"

    protocol = models.CharField("protocolo", max_length=20, unique=True, null=True, blank=True, editable=False)
    name = models.CharField("nome", max_length=150)
    phone = models.CharField("telefone", max_length=20)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    email = models.EmailField("e-mail")
    purpose = models.CharField("finalidade", max_length=10, choices=Purpose.choices, default=Purpose.VENDA)
    city = models.CharField("cidade desejada", max_length=100)
    neighborhoods = models.CharField("bairros de preferência", max_length=255, blank=True,
                                     help_text="Separe por vírgula")
    property_type = models.CharField("tipo de imóvel", max_length=20, choices=PropertyType.choices, blank=True)
    min_price = models.DecimalField("valor mínimo (R$)", max_digits=14, decimal_places=2, null=True, blank=True)
    max_price = models.DecimalField("valor máximo (R$)", max_digits=14, decimal_places=2, null=True, blank=True)
    bedrooms = models.PositiveSmallIntegerField("quartos (mínimo)", default=0)
    parking_spaces = models.PositiveSmallIntegerField("vagas (mínimo)", default=0)
    features = models.ManyToManyField("properties.Feature", blank=True, verbose_name="características desejadas")
    wants_pool = models.BooleanField("quer piscina", default=False)
    notes = models.TextField("outras características desejadas", blank=True)
    timeframe = models.CharField("prazo estimado para compra", max_length=6, choices=Timeframe.choices,
                                 default=Timeframe.M6)
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="buy_intents")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="buy_intents", verbose_name="corretor responsável")
    is_active = models.BooleanField("ativa", default=True)
    consent_at = models.DateTimeField("consentimento LGPD em", null=True, blank=True)

    class Meta:
        verbose_name = "intenção de compra (quero comprar)"
        verbose_name_plural = "intenções de compra (quero comprar)"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.protocol} — {self.name}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.protocol:
            self.protocol = _protocol("COM", self.pk, self.created_at)
            BuyIntent.objects.filter(pk=self.pk).update(protocol=self.protocol)

    @builtins.property
    def neighborhood_list(self) -> list[str]:
        return [n.strip() for n in self.neighborhoods.split(",") if n.strip()]


class PropertyMatch(models.Model):
    """Compatibilidade identificada entre um interessado e um imóvel."""

    intent = models.ForeignKey(BuyIntent, on_delete=models.CASCADE, related_name="matches")
    property = models.ForeignKey("properties.Property", on_delete=models.CASCADE, related_name="matches")
    score = models.PositiveSmallIntegerField("compatibilidade (%)")
    reasons = models.CharField("motivos", max_length=255, blank=True)
    contacted = models.BooleanField("cliente contatado", default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "compatibilidade"
        verbose_name_plural = "compatibilidades"
        ordering = ["-score", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["intent", "property"], name="unique_match")]

    def __str__(self) -> str:
        return f"{self.intent_id} × {self.property_id} ({self.score}%)"

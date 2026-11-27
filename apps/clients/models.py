import builtins
from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Client(TimeStampedModel):
    class Interest(models.TextChoices):
        COMPRA = "compra", "Comprar imóvel"
        ALUGUEL = "aluguel", "Alugar imóvel"
        VENDA = "venda", "Vender imóvel (proprietário)"
        LOCACAO = "locacao", "Colocar imóvel para locação"
        INVESTIMENTO = "investimento", "Investimento"

    class Source(models.TextChoices):
        SITE = "site", "Site"
        WHATSAPP = "whatsapp", "WhatsApp"
        TELEFONE = "telefone", "Telefone"
        INDICACAO = "indicacao", "Indicação"
        PORTAL = "portal", "Portais imobiliários"
        REDES = "redes", "Redes sociais"
        PLACA = "placa", "Placa / faixada"
        PRESENCIAL = "presencial", "Visita à imobiliária"
        OUTRO = "outro", "Outro"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="client_profile", verbose_name="conta no site")
    name = models.CharField("nome", max_length=150)
    email = models.EmailField("e-mail", blank=True, db_index=True)
    phone = models.CharField("telefone", max_length=20, blank=True)
    whatsapp = models.CharField("WhatsApp", max_length=20, blank=True)
    document = models.CharField("CPF/CNPJ", max_length=20, blank=True)
    city = models.CharField("cidade", max_length=100, blank=True)
    interest_type = models.CharField("tipo de interesse", max_length=15, choices=Interest.choices,
                                     default=Interest.COMPRA)
    source = models.CharField("origem do lead", max_length=15, choices=Source.choices, default=Source.SITE,
                              db_index=True)
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="clients", verbose_name="corretor responsável")
    notes = models.TextField("observações", blank=True)
    consent_at = models.DateTimeField("consentimento LGPD em", null=True, blank=True)
    is_anonymized = models.BooleanField("anonimizado", default=False)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.name

    @builtins.property
    def contact_phone(self) -> str:
        return self.whatsapp or self.phone


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    property = models.ForeignKey("properties.Property", on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "favorito"
        verbose_name_plural = "favoritos"
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "property"], name="unique_favorite")]

    def __str__(self) -> str:
        return f"{self.user} ♥ {self.property.code}"

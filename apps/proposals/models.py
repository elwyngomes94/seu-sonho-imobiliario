import builtins
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.images import unique_upload_path
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_document_file


class Proposal(TimeStampedModel):
    class Kind(models.TextChoices):
        COMPRA = "compra", "Compra"
        LOCACAO = "locacao", "Locação"

    class Status(models.TextChoices):
        ANALYSIS = "analysis", "Em análise"
        SENT = "sent", "Enviada ao proprietário"
        COUNTER = "counter", "Contraproposta"
        ACCEPTED = "accepted", "Aceita"
        REFUSED = "refused", "Recusada"
        CANCELED = "canceled", "Cancelada"

    OPEN_STATUSES = [Status.ANALYSIS, Status.SENT, Status.COUNTER]

    code = models.CharField("código", max_length=20, unique=True, null=True, blank=True, editable=False)
    property = models.ForeignKey("properties.Property", on_delete=models.PROTECT, related_name="proposals",
                                 verbose_name="imóvel")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="proposals",
                               verbose_name="comprador / locatário")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="proposals", verbose_name="corretor")
    opportunity = models.ForeignKey("crm.Opportunity", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="proposals")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.COMPRA)
    listed_value = models.DecimalField("valor anunciado (R$)", max_digits=14, decimal_places=2)
    offered_value = models.DecimalField("valor proposto (R$)", max_digits=14, decimal_places=2)
    current_value = models.DecimalField("valor em negociação (R$)", max_digits=14, decimal_places=2, null=True,
                                        blank=True)
    down_payment = models.DecimalField("entrada / sinal (R$)", max_digits=14, decimal_places=2, null=True,
                                       blank=True)
    payment_method = models.CharField("forma de pagamento", max_length=120, blank=True,
                                      help_text="Ex.: à vista, financiamento, FGTS, permuta")
    conditions = models.TextField("condições", blank=True)
    valid_until = models.DateField("validade da proposta", null=True, blank=True)
    status = models.CharField("status", max_length=10, choices=Status.choices, default=Status.ANALYSIS,
                              db_index=True)
    closed_at = models.DateTimeField("encerrada em", null=True, blank=True)

    class Meta:
        verbose_name = "proposta"
        verbose_name_plural = "propostas"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.code} — {self.property.code}"

    def save(self, *args, **kwargs):
        if self.current_value is None:
            self.current_value = self.offered_value
        if self.status in (self.Status.ACCEPTED, self.Status.REFUSED, self.Status.CANCELED) and not self.closed_at:
            self.closed_at = timezone.now()
        super().save(*args, **kwargs)
        if not self.code:
            self.code = f"PRO-{self.created_at.year}-{self.pk:05d}"
            Proposal.objects.filter(pk=self.pk).update(code=self.code)

    @builtins.property
    def discount_pct(self) -> Decimal:
        if not self.listed_value:
            return Decimal("0")
        value = self.current_value or self.offered_value
        return ((self.listed_value - value) / self.listed_value * 100).quantize(Decimal("0.1"))

    @builtins.property
    def is_open(self) -> bool:
        return self.status in self.OPEN_STATUSES


def proposal_doc_path(instance, filename):
    return unique_upload_path(f"proposals/{instance.proposal_id}", filename)


class ProposalDocument(models.Model):
    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name="documents")
    file = models.FileField("arquivo", upload_to=proposal_doc_path, validators=[validate_document_file])
    description = models.CharField("descrição", max_length=140, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "documento da proposta"
        verbose_name_plural = "documentos da proposta"
        ordering = ["-created_at"]

    @builtins.property
    def filename(self) -> str:
        return self.file.name.rsplit("/", 1)[-1]

    def __str__(self) -> str:
        return self.description or self.filename


class ProposalEvent(models.Model):
    """Histórico da negociação: envio, contrapropostas, aceite, recusa."""

    class Side(models.TextChoices):
        BUYER = "buyer", "Comprador / locatário"
        OWNER = "owner", "Proprietário"
        AGENCY = "agency", "Imobiliária"

    proposal = models.ForeignKey(Proposal, on_delete=models.CASCADE, related_name="events")
    status = models.CharField(max_length=10, choices=Proposal.Status.choices)
    side = models.CharField("parte", max_length=10, choices=Side.choices, default=Side.AGENCY)
    value = models.DecimalField("valor (R$)", max_digits=14, decimal_places=2, null=True, blank=True)
    note = models.TextField("observação", blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_status_display()} — {self.created_at:%d/%m/%Y %H:%M}"

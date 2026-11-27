import builtins
from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


class Opportunity(TimeStampedModel):
    """Oportunidade de negócio no funil de vendas."""

    class Stage(models.TextChoices):
        NEW = "new", "Novo lead"
        FIRST_CONTACT = "first_contact", "Primeiro contato"
        INTERESTED = "interested", "Cliente interessado"
        VISIT_SCHEDULED = "visit_scheduled", "Visita agendada"
        VISIT_DONE = "visit_done", "Visita realizada"
        PROPOSAL_SENT = "proposal_sent", "Proposta enviada"
        NEGOTIATING = "negotiating", "Em negociação"
        WON = "won", "Venda concluída"
        LOST = "lost", "Perdido"

    STAGE_ORDER = [s.value for s in Stage]
    OPEN_STAGES = STAGE_ORDER[:7]
    CLOSED_STAGES = [Stage.WON, Stage.LOST]

    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="opportunities",
                               verbose_name="cliente")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="opportunities", verbose_name="corretor")
    property = models.ForeignKey("properties.Property", null=True, blank=True, on_delete=models.SET_NULL,
                                 related_name="opportunities", verbose_name="imóvel de interesse")
    title = models.CharField("título", max_length=160, blank=True)
    stage = models.CharField("etapa", max_length=20, choices=Stage.choices, default=Stage.NEW, db_index=True)
    source = models.CharField("origem", max_length=15, blank=True)
    expected_value = models.DecimalField("valor estimado (R$)", max_digits=14, decimal_places=2, null=True,
                                         blank=True)
    lost_reason = models.CharField("motivo da perda", max_length=200, blank=True)
    stage_changed_at = models.DateTimeField("mudança de etapa em", auto_now_add=True)
    closed_at = models.DateTimeField("encerrada em", null=True, blank=True, db_index=True)

    class Meta:
        verbose_name = "oportunidade"
        verbose_name_plural = "oportunidades"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return self.title or f"{self.client} — {self.get_stage_display()}"

    @builtins.property
    def stage_index(self) -> int:
        return self.STAGE_ORDER.index(self.stage)

    @builtins.property
    def is_open(self) -> bool:
        return self.stage in self.OPEN_STAGES


class Interaction(models.Model):
    """Histórico de atendimento: cada contato com o cliente fica registrado."""

    class Kind(models.TextChoices):
        CALL = "call", "Ligação"
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "E-mail"
        MEETING = "meeting", "Reunião"
        VISIT = "visit", "Visita"
        NOTE = "note", "Observação"
        SYSTEM = "system", "Registro automático"

    client = models.ForeignKey("clients.Client", on_delete=models.CASCADE, related_name="interactions",
                               verbose_name="cliente")
    opportunity = models.ForeignKey(Opportunity, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="interactions", verbose_name="oportunidade")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="interactions", verbose_name="corretor")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices, default=Kind.NOTE)
    description = models.TextField("descrição")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name="registrado por")
    created_at = models.DateTimeField("data", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "interação"
        verbose_name_plural = "histórico de atendimento"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} — {self.client}"

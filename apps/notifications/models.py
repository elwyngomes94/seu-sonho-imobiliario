from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Notificação interna exibida no painel (sino) e na área do cliente."""

    class Category(models.TextChoices):
        LEAD = "lead", "Novo lead"
        APPOINTMENT = "appointment", "Visita"
        PROPOSAL = "proposal", "Proposta"
        PROPERTY = "property", "Imóvel"
        MATCH = "match", "Compatibilidade"
        SELL = "sell", "Captação"
        PRIVACY = "privacy", "LGPD"
        SYSTEM = "system", "Sistema"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications",
                                  verbose_name="destinatário")
    title = models.CharField("título", max_length=160)
    message = models.TextField("mensagem", blank=True)
    url = models.CharField("link", max_length=255, blank=True)
    category = models.CharField("categoria", max_length=15, choices=Category.choices, default=Category.SYSTEM)
    is_read = models.BooleanField("lida", default=False, db_index=True)
    created_at = models.DateTimeField("criada em", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "notificação"
        verbose_name_plural = "notificações"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title


class OutboundMessage(models.Model):
    """Registro de e-mails e mensagens de WhatsApp enviados (auditoria e reenvio)."""

    class Channel(models.TextChoices):
        EMAIL = "email", "E-mail"
        WHATSAPP = "whatsapp", "WhatsApp"

    class Status(models.TextChoices):
        SENT = "sent", "Enviado"
        FAILED = "failed", "Falhou"
        SKIPPED = "skipped", "Não enviado (canal desativado)"

    channel = models.CharField("canal", max_length=10, choices=Channel.choices)
    to = models.CharField("destinatário", max_length=255)
    subject = models.CharField("assunto / modelo", max_length=255, blank=True)
    body = models.TextField("conteúdo", blank=True)
    status = models.CharField("status", max_length=10, choices=Status.choices)
    error = models.TextField("erro", blank=True)
    external_id = models.CharField("ID externo", max_length=120, blank=True)
    created_at = models.DateTimeField("data", auto_now_add=True)

    class Meta:
        verbose_name = "mensagem enviada"
        verbose_name_plural = "mensagens enviadas"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_channel_display()} → {self.to} ({self.get_status_display()})"

import builtins
import datetime as dt

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Appointment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando confirmação"
        CONFIRMED = "confirmed", "Confirmado"
        RESCHEDULED = "rescheduled", "Reagendado"
        DONE = "done", "Realizado"
        CANCELED = "canceled", "Cancelado"

    ACTIVE_STATUSES = [Status.PENDING, Status.CONFIRMED, Status.RESCHEDULED]
    STATUS_COLORS = {
        "pending": "#C9A24B", "confirmed": "#1F7A4D", "rescheduled": "#2D6CDF", "done": "#0B1F3A",
        "canceled": "#9AA3AF",
    }

    property = models.ForeignKey("properties.Property", on_delete=models.CASCADE, related_name="appointments",
                                 verbose_name="imóvel")
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="appointments", verbose_name="cliente")
    broker = models.ForeignKey("brokers.Broker", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="appointments", verbose_name="corretor responsável")
    name = models.CharField("nome do interessado", max_length=150)
    phone = models.CharField("telefone", max_length=20)
    email = models.EmailField("e-mail", blank=True)
    date = models.DateField("data", db_index=True)
    time = models.TimeField("horário")
    notes = models.TextField("observações do cliente", blank=True)
    status = models.CharField("status", max_length=12, choices=Status.choices, default=Status.PENDING,
                              db_index=True)
    internal_notes = models.TextField("observações internas", blank=True)
    cancel_reason = models.CharField("motivo do cancelamento/recusa", max_length=255, blank=True)
    feedback = models.TextField("registro da visita realizada", blank=True,
                                help_text="Impressões do cliente, objeções, próximos passos.")
    client_rating = models.PositiveSmallIntegerField("interesse do cliente (1-5)", null=True, blank=True)
    confirmation_sent_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        verbose_name = "visita"
        verbose_name_plural = "visitas"
        ordering = ["date", "time"]
        constraints = [
            # Proteção no banco contra agendamento duplicado do mesmo corretor no mesmo horário.
            models.UniqueConstraint(
                fields=["broker", "date", "time"],
                condition=Q(status__in=["pending", "confirmed", "rescheduled"]),
                name="unique_active_broker_slot",
            )
        ]

    def __str__(self) -> str:
        return f"{self.date:%d/%m/%Y} {self.time:%H:%M} — {self.property.code} — {self.name}"

    @builtins.property
    def start(self) -> dt.datetime:
        return timezone.make_aware(dt.datetime.combine(self.date, self.time))

    @builtins.property
    def end(self) -> dt.datetime:
        return self.start + dt.timedelta(minutes=settings.VISIT_DURATION_MINUTES)

    @builtins.property
    def is_active(self) -> bool:
        return self.status in self.ACTIVE_STATUSES

    @builtins.property
    def is_past(self) -> bool:
        return self.start < timezone.now()

    @builtins.property
    def color(self) -> str:
        return self.STATUS_COLORS.get(self.status, "#0B1F3A")


class AppointmentEvent(models.Model):
    """Linha do tempo da visita (solicitação, confirmação, reagendamento...)."""

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="events")
    status = models.CharField("status", max_length=12, choices=Appointment.Status.choices)
    note = models.TextField("observação", blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "histórico da visita"
        verbose_name_plural = "históricos das visitas"

    def __str__(self) -> str:
        return f"{self.get_status_display()} — {self.created_at:%d/%m/%Y %H:%M}"

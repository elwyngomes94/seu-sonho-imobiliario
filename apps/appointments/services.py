"""Regras de agendamento: disponibilidade do corretor, duplicidade e notificações."""
from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from .models import Appointment, AppointmentEvent

Status = Appointment.Status


def _duration() -> dt.timedelta:
    return dt.timedelta(minutes=settings.VISIT_DURATION_MINUTES)


def business_slots(date: dt.date) -> list[dt.time]:
    """Horários de início possíveis no expediente configurado."""
    if date.weekday() not in settings.VISIT_WEEKDAYS:
        return []
    slots = []
    step = settings.VISIT_DURATION_MINUTES
    current = dt.datetime.combine(date, dt.time(settings.VISIT_START_HOUR, 0))
    last_start = dt.datetime.combine(date, dt.time(settings.VISIT_END_HOUR, 0)) - _duration()
    while current <= last_start:
        slots.append(current.time())
        current += dt.timedelta(minutes=step)
    return slots


def broker_conflicts(broker, date: dt.date, time: dt.time, exclude_pk: int | None = None):
    """Visitas ativas do corretor que se sobrepõem ao horário pedido."""
    if broker is None:
        return Appointment.objects.none()
    start = dt.datetime.combine(date, time)
    end = start + _duration()
    qs = Appointment.objects.filter(broker=broker, date=date, status__in=Appointment.ACTIVE_STATUSES)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    ids = []
    for appt in qs:
        a_start = dt.datetime.combine(appt.date, appt.time)
        if a_start < end and start < a_start + _duration():
            ids.append(appt.pk)
    return Appointment.objects.filter(pk__in=ids)


def broker_on_time_off(broker, date: dt.date, time: dt.time) -> bool:
    if broker is None:
        return False
    start = timezone.make_aware(dt.datetime.combine(date, time))
    end = start + _duration()
    return broker.time_off.filter(start__lt=end, end__gt=start).exists()


def validate_slot(broker, date: dt.date, time: dt.time, *, exclude_pk: int | None = None,
                  enforce_business_hours: bool = True) -> None:
    now = timezone.localtime()
    requested = timezone.make_aware(dt.datetime.combine(date, time))
    if requested < now + dt.timedelta(hours=settings.VISIT_MIN_ADVANCE_HOURS):
        raise ValidationError(
            f"Escolha um horário com pelo menos {settings.VISIT_MIN_ADVANCE_HOURS}h de antecedência.")
    if enforce_business_hours and time not in business_slots(date):
        raise ValidationError("Horário fora do expediente de visitas.")
    if broker_on_time_off(broker, date, time):
        raise ValidationError("O corretor não estará disponível neste horário. Escolha outro horário.")
    if broker_conflicts(broker, date, time, exclude_pk).exists():
        raise ValidationError("Este horário já está reservado para o corretor. Escolha outro horário.")


def available_slots(broker, date: dt.date) -> list[str]:
    result = []
    for slot in business_slots(date):
        try:
            validate_slot(broker, date, slot)
        except ValidationError:
            continue
        result.append(slot.strftime("%H:%M"))
    return result


def check_duplicate_request(*, property, email: str, phone: str, date: dt.date) -> None:
    from apps.core.validators import only_digits

    qs = Appointment.objects.filter(property=property, date=date, status__in=Appointment.ACTIVE_STATUSES)
    digits = only_digits(phone)[-9:]
    for appt in qs:
        if (email and appt.email.lower() == email.lower()) or (digits and only_digits(appt.phone).endswith(digits)):
            raise ValidationError("Você já tem uma visita solicitada para este imóvel nesta data. "
                                  "Para alterar, fale com o corretor ou acesse sua conta.")


# --------------------------------------------------------------------------- operações
def _record(appt: Appointment, user=None, note: str = "") -> None:
    AppointmentEvent.objects.create(appointment=appt, status=appt.status, note=note, user=user)


@transaction.atomic
def create_appointment(*, property, name: str, phone: str, date: dt.date, time: dt.time, email: str = "",
                       notes: str = "", broker=None, user=None, source: str = "site",
                       enforce_business_hours: bool = True) -> Appointment:
    broker = broker or property.broker
    validate_slot(broker, date, time, enforce_business_hours=enforce_business_hours)
    check_duplicate_request(property=property, email=email, phone=phone, date=date)

    from apps.clients.models import Client
    from apps.clients.services import get_or_create_client
    from apps.crm.services import advance

    client = get_or_create_client(
        name=name, email=email, phone=phone, whatsapp=phone, broker=broker, property=property,
        user=user, source=source if source in Client.Source.values else Client.Source.SITE,
        interest=Client.Interest.ALUGUEL if property.is_rent else Client.Interest.COMPRA,
    )
    try:
        with transaction.atomic():
            appt = Appointment.objects.create(
                property=property, client=client, broker=broker, name=name, phone=phone, email=email, date=date,
                time=time, notes=notes,
                created_by=user if user is not None and getattr(user, "is_authenticated", False) else None,
            )
    except IntegrityError as exc:
        raise ValidationError("Este horário acabou de ser reservado. Escolha outro horário.") from exc
    _record(appt, user if getattr(user, "is_authenticated", False) else None, "Solicitação de visita recebida.")
    advance(client, "visit_scheduled", property=property, broker=broker)
    transaction.on_commit(lambda: notify_new_request(appt))
    return appt


@transaction.atomic
def change_status(appt: Appointment, status: str, *, user=None, note: str = "", notify_client: bool = True):
    appt.status = status
    if status == Status.CANCELED:
        appt.cancel_reason = note or appt.cancel_reason
    appt.save()
    _record(appt, user, note)
    if status == Status.DONE and appt.client_id:
        from apps.crm.models import Interaction
        from apps.crm.services import advance

        advance(appt.client, "visit_done", property=appt.property, broker=appt.broker, user=user)
        Interaction.objects.create(client=appt.client, broker=appt.broker, kind=Interaction.Kind.VISIT,
                                   created_by=user,
                                   description=f"Visita realizada ao imóvel {appt.property.code}. "
                                               f"{appt.feedback or note}".strip())
    if notify_client:
        transaction.on_commit(lambda: notify_status_change(appt))
    return appt


@transaction.atomic
def reschedule(appt: Appointment, date: dt.date, time: dt.time, *, user=None, note: str = "",
               enforce_business_hours: bool = False) -> Appointment:
    validate_slot(appt.broker, date, time, exclude_pk=appt.pk, enforce_business_hours=enforce_business_hours)
    old = f"{appt.date:%d/%m/%Y} {appt.time:%H:%M}"
    appt.date, appt.time = date, time
    appt.status = Status.RESCHEDULED
    appt.reminder_sent_at = None
    try:
        with transaction.atomic():
            appt.save()
    except IntegrityError as exc:
        raise ValidationError("Este horário já está reservado para o corretor.") from exc
    _record(appt, user, f"Reagendada de {old} para {date:%d/%m/%Y} {time:%H:%M}. {note}".strip())
    transaction.on_commit(lambda: notify_status_change(appt))
    return appt


# --------------------------------------------------------------------------- notificações
def _when(appt: Appointment) -> str:
    return f"{appt.date:%d/%m/%Y} às {appt.time:%H:%M}"


def notify_new_request(appt: Appointment) -> None:
    from apps.notifications.services import notify_broker, send_email

    url = reverse("panel_appointments:detail", args=[appt.pk])
    notify_broker(appt.broker, "Nova solicitação de visita",
                  f"{appt.name} quer visitar {appt.property.code} em {_when(appt)}.", url=url,
                  category="appointment", also_admins=False)
    if appt.email:
        send_email(appt.email, "Recebemos sua solicitação de visita", "appointments/emails/requested.txt",
                   {"appt": appt})


def notify_status_change(appt: Appointment) -> None:
    from apps.notifications.services import notify, send_email, send_whatsapp

    templates = {
        Status.CONFIRMED: ("Visita confirmada", "appointments/emails/confirmed.txt"),
        Status.RESCHEDULED: ("Visita reagendada", "appointments/emails/rescheduled.txt"),
        Status.CANCELED: ("Visita cancelada", "appointments/emails/canceled.txt"),
        Status.DONE: ("Obrigado pela visita", "appointments/emails/done.txt"),
    }
    if appt.status not in templates:
        return
    subject, template = templates[appt.status]
    if appt.email:
        send_email(appt.email, f"{subject} — {appt.property.code}", template, {"appt": appt})
    if appt.status in (Status.CONFIRMED, Status.RESCHEDULED):
        send_whatsapp(
            appt.phone,
            f"Olá, {appt.name.split()[0]}! Sua visita ao imóvel {appt.property.code} está confirmada para "
            f"{_when(appt)}. Corretor(a): {appt.broker or 'nossa equipe'}.",
            template=settings.WHATSAPP_TEMPLATE_VISIT_CONFIRMED,
            params=[appt.name.split()[0], appt.property.code, _when(appt), str(appt.broker or "nossa equipe")],
        )
        Appointment.objects.filter(pk=appt.pk).update(confirmation_sent_at=timezone.now())
    if appt.client_id and appt.client.user_id:
        notify([appt.client.user], subject, f"{appt.property.title} — {_when(appt)}",
               url=reverse("clients:appointments"), category="appointment")
    if appt.status == Status.CANCELED and appt.broker is not None and appt.broker.user is not None:
        notify([appt.broker.user], "Visita cancelada",
               f"{appt.name} — {appt.property.code} — {_when(appt)}",
               url=reverse("panel_appointments:detail", args=[appt.pk]), category="appointment")


def send_reminders(now: dt.datetime | None = None) -> int:
    """Envia lembretes das visitas confirmadas nas próximas N horas. Retorna quantas foram enviadas."""
    from apps.notifications.services import notify, send_email, send_whatsapp

    now = now or timezone.now()
    limit = now + dt.timedelta(hours=settings.VISIT_REMINDER_HOURS)
    qs = Appointment.objects.filter(
        status__in=[Status.CONFIRMED, Status.RESCHEDULED], reminder_sent_at__isnull=True,
        date__gte=timezone.localdate(now), date__lte=timezone.localtime(limit).date(),
    ).select_related("property", "broker", "broker__user")
    sent = 0
    for appt in qs:
        if not (now <= appt.start <= limit):
            continue
        if appt.email:
            send_email(appt.email, f"Lembrete: visita amanhã — {appt.property.code}",
                       "appointments/emails/reminder.txt", {"appt": appt})
        send_whatsapp(appt.phone,
                      f"Lembrete: sua visita ao imóvel {appt.property.code} é em {_when(appt)}. "
                      f"Endereço: {appt.property.public_address}.",
                      template=settings.WHATSAPP_TEMPLATE_VISIT_REMINDER,
                      params=[appt.name.split()[0], appt.property.code, _when(appt)])
        if appt.broker and appt.broker.user:
            notify([appt.broker.user], "Lembrete de visita",
                   f"{appt.name} — {appt.property.code} — {_when(appt)}",
                   url=reverse("panel_appointments:detail", args=[appt.pk]), category="appointment")
        appt.reminder_sent_at = timezone.now()
        appt.save(update_fields=["reminder_sent_at"])
        sent += 1
    return sent

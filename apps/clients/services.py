"""Centraliza a entrada de leads: todo contato vira (ou atualiza) um cliente no CRM."""
from __future__ import annotations

from django.db.models import Q
from django.utils import timezone

from apps.core.validators import only_digits

from .models import Client


def find_client(email: str = "", phone: str = "") -> Client | None:
    email = (email or "").strip().lower()
    digits = only_digits(phone)
    if email:
        client = Client.objects.filter(email__iexact=email, is_anonymized=False).first()
        if client:
            return client
    if len(digits) >= 10:
        for c in Client.objects.filter(is_anonymized=False).filter(
                Q(phone__icontains=digits[-8:]) | Q(whatsapp__icontains=digits[-8:]))[:20]:
            if only_digits(c.phone).endswith(digits[-9:]) or only_digits(c.whatsapp).endswith(digits[-9:]):
                return c
    return None


def get_or_create_client(*, name: str, email: str = "", phone: str = "", whatsapp: str = "",
                         interest: str = Client.Interest.COMPRA, source: str = Client.Source.SITE, broker=None,
                         user=None, city: str = "", note: str = "", consent: bool = True,
                         create_opportunity: bool = True, property=None) -> Client:
    """Localiza o cliente por e-mail/telefone ou cria um novo; também abre oportunidade no funil."""
    client = None
    if user is not None and getattr(user, "is_authenticated", False):
        client = Client.objects.filter(user=user).first()
    if client is None:
        client = find_client(email, phone or whatsapp)
    created = client is None
    if created:
        client = Client.objects.create(
            name=name, email=(email or "").lower(), phone=phone, whatsapp=whatsapp or phone, interest_type=interest,
            source=source, broker=broker, city=city, consent_at=timezone.now() if consent else None,
            user=user if user is not None and getattr(user, "is_authenticated", False) else None,
        )
    else:
        changed = []
        for field, value in (("phone", phone), ("whatsapp", whatsapp), ("city", city)):
            if value and not getattr(client, field):
                setattr(client, field, value)
                changed.append(field)
        if email and not client.email:
            client.email = email.lower()
            changed.append("email")
        if broker is not None and client.broker_id is None:
            client.broker = broker
            changed.append("broker")
        if consent and not client.consent_at:
            client.consent_at = timezone.now()
            changed.append("consent_at")
        if changed:
            client.save(update_fields=changed + ["updated_at"])

    from apps.crm.models import Interaction
    from apps.crm.services import ensure_opportunity

    if note:
        Interaction.objects.create(client=client, broker=client.broker, kind=Interaction.Kind.SYSTEM,
                                   description=note)
    if create_opportunity:
        ensure_opportunity(client, property=property, broker=broker or client.broker, source=source)
    return client


def link_client_to_user(user) -> Client:
    """Ao criar conta, vincula cadastros anteriores feitos com o mesmo e-mail."""
    client = Client.objects.filter(email__iexact=user.email, user__isnull=True, is_anonymized=False).first()
    if client:
        client.user = user
        client.save(update_fields=["user", "updated_at"])
        return client
    return Client.objects.create(user=user, name=user.get_full_name() or user.email, email=user.email,
                                 phone=user.phone, whatsapp=user.whatsapp or user.phone,
                                 consent_at=user.privacy_accepted_at or timezone.now())

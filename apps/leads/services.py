"""Fluxos de captação: contato, quero vender, quero comprar e conversão em imóvel."""
from __future__ import annotations

import os

from django.core.files.base import ContentFile
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.clients.models import Client
from apps.clients.services import get_or_create_client
from apps.notifications.services import notify_admins, notify_broker, send_email

from .models import BuyIntent, ContactRequest, SellRequest, SellRequestEvent, SellRequestPhoto


# --------------------------------------------------------------------------- contato
@transaction.atomic
def register_contact(*, name, email="", phone="", message="", property=None, kind=ContactRequest.Kind.INFO,
                     user=None) -> ContactRequest:
    broker = property.broker if property is not None else None
    client = get_or_create_client(
        name=name, email=email, phone=phone, whatsapp=phone, broker=broker, property=property, user=user,
        source=Client.Source.WHATSAPP if kind == ContactRequest.Kind.WHATSAPP else Client.Source.SITE,
        interest=Client.Interest.ALUGUEL if property is not None and property.is_rent else Client.Interest.COMPRA,
        note=f"Pedido de informações{f' sobre {property.code}' if property else ''}: {message}"[:2000],
    )
    req = ContactRequest.objects.create(kind=kind, property=property, client=client, broker=broker or client.broker,
                                        name=name, email=email, phone=phone, message=message)
    title = f"Novo lead: {name}"
    body = f"{req.get_kind_display()}" + (f" — imóvel {property.code}" if property else "") + f". {message[:120]}"
    url = reverse("panel_clients:detail", args=[client.pk])
    transaction.on_commit(lambda: notify_broker(req.broker, title, body, url=url, category="lead"))
    return req


# --------------------------------------------------------------------------- quero vender
def _event(req: SellRequest, user=None, note: str = "") -> None:
    SellRequestEvent.objects.create(request=req, status=req.status, note=note, user=user)


@transaction.atomic
def create_sell_request(data: dict, photos: list, user=None) -> SellRequest:
    req = SellRequest.objects.create(consent_at=timezone.now(), **data)
    for f in photos:
        SellRequestPhoto.objects.create(request=req, image=f)
    req.refresh_from_db(fields=["protocol"])
    interest = Client.Interest.LOCACAO if req.purpose == "aluguel" else Client.Interest.VENDA
    client = get_or_create_client(name=req.name, email=req.email, phone=req.phone, whatsapp=req.whatsapp,
                                  interest=interest, user=user, city=req.city, create_opportunity=False,
                                  note=f"Quero vender/alugar — protocolo {req.protocol}")
    req.client = client
    req.save(update_fields=["client"])
    _event(req, None, "Solicitação recebida pelo site.")

    def _notify():
        notify_admins("Novo imóvel para captação",
                      f"{req.name} quer {req.get_purpose_display().lower()} um(a) {req.get_property_type_display()} "
                      f"em {req.neighborhood}, {req.city}. Protocolo {req.protocol}.",
                      url=reverse("panel_leads:sell_detail", args=[req.pk]), category="sell")
        from django.conf import settings

        if settings.ADMIN_NOTIFICATION_EMAILS:
            send_email(settings.ADMIN_NOTIFICATION_EMAILS, f"Nova captação {req.protocol}",
                       "leads/emails/sell_admin.txt", {"req": req})
        send_email(req.email, f"Recebemos seu imóvel — protocolo {req.protocol}", "leads/emails/sell_received.txt",
                   {"req": req})

    transaction.on_commit(_notify)
    return req


@transaction.atomic
def update_sell_status(req: SellRequest, status: str, *, user=None, note: str = "", broker=None) -> SellRequest:
    if broker is not None and broker != req.broker:
        req.broker = broker
        if req.client and not req.client.broker_id:
            req.client.broker = broker
            req.client.save(update_fields=["broker"])
        note = f"Encaminhado para {broker}. {note}".strip()
        url = reverse("panel_leads:sell_detail", args=[req.pk])
        transaction.on_commit(lambda: notify_broker(
            broker, "Captação encaminhada para você", f"{req.protocol} — {req.name} ({req.neighborhood}).",
            url=url, category="sell"))
    req.status = status
    req.save()
    _event(req, user, note)
    return req


@transaction.atomic
def convert_to_property(req: SellRequest, user=None):
    """Transforma a solicitação aprovada em imóvel, reaproveitando dados e fotos."""
    from apps.properties.models import Owner, Property, PropertyPhoto

    if req.converted_property_id:
        return req.converted_property
    owner = Owner.objects.create(name=req.name, phone=req.phone, whatsapp=req.whatsapp, email=req.email,
                                 notes=f"Origem: captação {req.protocol}")
    area = req.area or 0
    prop = Property.objects.create(
        title=f"{req.get_property_type_display()} em {req.neighborhood}",
        property_type=req.property_type, purpose=req.purpose, price=req.desired_price or 0,
        address=req.address, neighborhood=req.neighborhood, city=req.city, state=(req.state or "SP")[:2],
        zipcode=req.zipcode or "00000-000", total_area=area, built_area=area, bedrooms=req.bedrooms,
        bathrooms=req.bathrooms, parking_spaces=req.parking_spaces,
        description=req.description or "Descrição em elaboração.", broker=req.broker, owner=owner,
        status=Property.Status.DRAFT, created_by=user,
    )
    for i, photo in enumerate(req.photos.all()):
        photo.image.open("rb")
        try:
            content = ContentFile(photo.image.read())
        finally:
            photo.image.close()
        new = PropertyPhoto(property=prop, order=i, is_cover=(i == 0))
        new.image.save(os.path.basename(photo.image.name), content, save=False)
        new.save()
    req.converted_property = prop
    req.status = SellRequest.Status.CAPTURED
    req.save()
    _event(req, user, f"Convertido no imóvel {prop.code}.")
    return prop


# --------------------------------------------------------------------------- quero comprar
@transaction.atomic
def create_buy_intent(data: dict, features, user=None) -> BuyIntent:
    intent = BuyIntent.objects.create(consent_at=timezone.now(), **data)
    if features:
        intent.features.set(features)
    intent.refresh_from_db(fields=["protocol"])
    client = get_or_create_client(
        name=intent.name, email=intent.email, phone=intent.phone, whatsapp=intent.whatsapp, user=user,
        city=intent.city,
        interest=Client.Interest.ALUGUEL if intent.purpose == "aluguel" else Client.Interest.COMPRA,
        note=f"Quero comprar — protocolo {intent.protocol}",
    )
    intent.client = client
    intent.broker = client.broker
    intent.save(update_fields=["client", "broker"])

    from .matching import matching_properties

    matches = matching_properties(intent, limit=5)
    url = reverse("panel_leads:buy_detail", args=[intent.pk])
    transaction.on_commit(lambda: notify_broker(
        intent.broker, "Novo interessado em comprar",
        f"{intent.name} procura em {intent.city}. {len(matches)} imóvel(is) compatível(is) já encontrado(s).",
        url=url, category="lead"))
    return intent

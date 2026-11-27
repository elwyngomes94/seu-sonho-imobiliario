"""Serviços de privacidade (LGPD): exportação e anonimização de dados pessoais."""
from __future__ import annotations

import uuid

from django.db import transaction
from django.db.models import Q


def export_personal_data(user) -> dict:
    """Reúne os dados pessoais do titular (direito de acesso / portabilidade)."""
    from apps.appointments.models import Appointment
    from apps.clients.models import Client, Favorite
    from apps.leads.models import BuyIntent, ContactRequest, SellRequest
    from apps.proposals.models import Proposal

    email = user.email
    client = Client.objects.filter(Q(user=user) | Q(email__iexact=email)).first()
    data = {
        "conta": {
            "nome": user.get_full_name(), "email": email, "telefone": user.phone, "whatsapp": user.whatsapp,
            "criada_em": user.date_joined, "aceite_privacidade": user.privacy_accepted_at,
            "aceita_novidades": user.marketing_opt_in,
        },
        "cadastro_cliente": None,
        "favoritos": [f.property.code for f in Favorite.objects.filter(user=user).select_related("property")],
        "visitas": list(Appointment.objects.filter(Q(email__iexact=email) | Q(client__user=user))
                        .values("property__code", "date", "time", "status", "notes")),
        "contatos": list(ContactRequest.objects.filter(email__iexact=email).values("created_at", "message")),
        "quero_vender": list(SellRequest.objects.filter(email__iexact=email)
                             .values("protocol", "created_at", "address", "city", "status")),
        "quero_comprar": list(BuyIntent.objects.filter(email__iexact=email)
                              .values("protocol", "created_at", "city", "min_price", "max_price")),
        "propostas": [],
    }
    if client:
        data["cadastro_cliente"] = {
            "nome": client.name, "email": client.email, "telefone": client.phone, "whatsapp": client.whatsapp,
            "interesse": client.get_interest_type_display(), "origem": client.get_source_display(),
        }
        data["propostas"] = list(Proposal.objects.filter(client=client)
                                 .values("code", "property__code", "offered_value", "status", "created_at"))
    return data


@transaction.atomic
def anonymize_person(email: str, user=None) -> dict:
    """Anonimiza dados pessoais, preservando registros exigidos por lei (propostas/contratos).

    Retorna um resumo do que foi feito.
    """
    from apps.appointments.models import Appointment
    from apps.clients.models import Client, Favorite
    from apps.crm.models import Interaction
    from apps.leads.models import BuyIntent, ContactRequest, SellRequest
    from apps.properties.models import PropertyView
    from apps.proposals.models import Proposal

    token = uuid.uuid4().hex[:10]
    anon_email = f"anonimizado-{token}@invalid.local"
    anon_name = "Titular anonimizado"
    summary: dict[str, int] = {}

    clients = Client.objects.filter(email__iexact=email)
    if user is not None:
        clients = clients | Client.objects.filter(user=user)
    client_ids = list(clients.values_list("pk", flat=True))
    legal_hold = Proposal.objects.filter(client_id__in=client_ids).exists()

    summary["contatos"] = ContactRequest.objects.filter(email__iexact=email).update(
        name=anon_name, email=anon_email, phone="", message="[removido a pedido do titular]")
    summary["visitas"] = Appointment.objects.filter(Q(email__iexact=email) | Q(client_id__in=client_ids)).update(
        name=anon_name, email=anon_email, phone="", notes="")
    summary["quero_comprar"] = BuyIntent.objects.filter(email__iexact=email).update(
        name=anon_name, email=anon_email, phone="", whatsapp="", is_active=False)
    summary["quero_vender"] = SellRequest.objects.filter(email__iexact=email).update(
        name=anon_name, email=anon_email, phone="", whatsapp="")
    Interaction.objects.filter(client_id__in=client_ids).update(description="[conteúdo removido — LGPD]")
    summary["clientes"] = Client.objects.filter(pk__in=client_ids).update(
        name=anon_name, email=anon_email, phone="", whatsapp="", document="", notes="", is_anonymized=True,
        user=None)

    if user is not None:
        summary["favoritos"] = Favorite.objects.filter(user=user).delete()[0]
        PropertyView.objects.filter(user=user).update(user=None)
        user.first_name, user.last_name = anon_name, ""
        user.email = anon_email
        user.phone = user.whatsapp = ""
        user.is_active = False
        user.set_unusable_password()
        user.save()
    summary["retencao_legal"] = int(legal_hold)
    return summary

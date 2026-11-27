from __future__ import annotations

from django.db import transaction
from django.urls import reverse

from apps.crm.models import Opportunity
from apps.crm.services import advance, ensure_opportunity, move_to_stage

from .models import Proposal, ProposalEvent

Status = Proposal.Status


@transaction.atomic
def create_proposal(proposal: Proposal, *, user=None) -> Proposal:
    if not proposal.listed_value:
        proposal.listed_value = proposal.property.price
    proposal.opportunity = ensure_opportunity(proposal.client, property=proposal.property, broker=proposal.broker)
    proposal.save()
    ProposalEvent.objects.create(proposal=proposal, status=proposal.status, side=ProposalEvent.Side.BUYER,
                                 value=proposal.offered_value, note="Proposta registrada.", user=user)
    advance(proposal.client, Opportunity.Stage.PROPOSAL_SENT, property=proposal.property, broker=proposal.broker,
            user=user, note=f"Proposta {proposal.code}")
    from apps.notifications.services import notify_admins

    url = reverse("panel_proposals:detail", args=[proposal.pk])
    transaction.on_commit(lambda: notify_admins(
        "Nova proposta registrada", f"{proposal.code} — {proposal.property.code} — {proposal.client}", url=url,
        category="proposal"))
    return proposal


@transaction.atomic
def change_status(proposal: Proposal, status: str, *, user=None, note: str = "", side: str = "agency",
                  value=None) -> Proposal:
    proposal.status = status
    if value:
        proposal.current_value = value
    proposal.save()
    ProposalEvent.objects.create(proposal=proposal, status=status, side=side, value=value, note=note, user=user)
    opp = proposal.opportunity
    if status in (Status.SENT, Status.COUNTER) and opp is not None and opp.is_open:
        advance(proposal.client, Opportunity.Stage.NEGOTIATING if status == Status.COUNTER
                else Opportunity.Stage.PROPOSAL_SENT, property=proposal.property, user=user)
    elif status == Status.ACCEPTED:
        from apps.properties.models import Property

        if opp is not None and opp.is_open:
            move_to_stage(opp, Opportunity.Stage.WON, user=user, note=f"Proposta {proposal.code} aceita")
        prop = proposal.property
        if prop.status in (Property.Status.PUBLISHED, Property.Status.PENDING, Property.Status.DRAFT):
            prop.status = Property.Status.RESERVED
            prop.save()
        # Demais propostas abertas do imóvel ficam registradas como recusadas.
        for other in prop.proposals.filter(status__in=Proposal.OPEN_STATUSES).exclude(pk=proposal.pk):
            other.status = Status.REFUSED
            other.save()
            ProposalEvent.objects.create(proposal=other, status=Status.REFUSED, note="Outra proposta foi aceita.",
                                         user=user)
    return proposal


def counter_offer(proposal: Proposal, *, value, side: str, note: str = "", user=None) -> Proposal:
    return change_status(proposal, Status.COUNTER, user=user, note=note, side=side, value=value)

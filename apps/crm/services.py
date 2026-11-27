"""Regras do funil de vendas."""
from __future__ import annotations

from django.utils import timezone

from .models import Interaction, Opportunity

Stage = Opportunity.Stage


def ensure_opportunity(client, *, property=None, broker=None, source: str = "") -> Opportunity:
    """Retorna a oportunidade aberta do cliente (para o imóvel, se houver) ou cria uma nova."""
    open_qs = client.opportunities.filter(stage__in=Opportunity.OPEN_STAGES)
    opp = None
    if property is not None:
        opp = open_qs.filter(property=property).first() or open_qs.filter(property__isnull=True).first()
        if opp is not None and opp.property_id is None:
            opp.property = property
            opp.expected_value = property.price
            opp.save(update_fields=["property", "expected_value", "updated_at"])
    else:
        opp = open_qs.first()
    if opp is None:
        opp = Opportunity.objects.create(
            client=client, broker=broker or client.broker, property=property, source=source or client.source,
            expected_value=getattr(property, "price", None),
            title=f"{client.name} — {property.code}" if property is not None else f"{client.name}",
        )
    return opp


def move_to_stage(opp: Opportunity, stage: str, *, user=None, note: str = "", lost_reason: str = "") -> Opportunity:
    if stage not in Opportunity.STAGE_ORDER or opp.stage == stage:
        return opp
    old = opp.get_stage_display()
    opp.stage = stage
    opp.stage_changed_at = timezone.now()
    opp.closed_at = timezone.now() if stage in Opportunity.CLOSED_STAGES else None
    if stage == Stage.LOST:
        opp.lost_reason = lost_reason or opp.lost_reason
    opp.save()
    Interaction.objects.create(
        client=opp.client, opportunity=opp, broker=opp.broker, kind=Interaction.Kind.SYSTEM, created_by=user,
        description=f"Funil: {old} → {opp.get_stage_display()}" + (f". {note}" if note else ""),
    )
    return opp


def advance(client, stage: str, *, property=None, broker=None, user=None, note: str = "") -> Opportunity | None:
    """Avança a oportunidade somente para frente (nunca retrocede, nem reabre fechadas)."""
    if client is None:
        return None
    opp = ensure_opportunity(client, property=property, broker=broker)
    if opp.STAGE_ORDER.index(stage) > opp.stage_index or stage in Opportunity.CLOSED_STAGES:
        if opp.is_open:
            move_to_stage(opp, stage, user=user, note=note)
    return opp


def funnel_summary(qs=None) -> dict:
    qs = qs if qs is not None else Opportunity.objects.all()
    counts = {s: 0 for s in Opportunity.STAGE_ORDER}
    for row in qs.values("stage"):
        counts[row["stage"]] = counts.get(row["stage"], 0) + 1
    total = sum(counts.values())
    won, lost = counts[Stage.WON], counts[Stage.LOST]
    # quantos chegaram pelo menos até cada etapa (funil cumulativo, sem contar perdidos)
    reached = {}
    running = 0
    for s in reversed(Opportunity.STAGE_ORDER[:-1]):
        running += counts[s]
        reached[s] = running
    return {
        "counts": counts,
        "total": total,
        "won": won,
        "lost": lost,
        "conversion_rate": round(won / (won + lost) * 100, 1) if (won + lost) else 0.0,
        "lead_to_win": round(won / total * 100, 1) if total else 0.0,
        "reached": reached,
    }

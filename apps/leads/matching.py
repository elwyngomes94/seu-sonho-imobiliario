"""Compatibilidade automática entre preferências de compradores e imóveis disponíveis.

A pontuação vai de 0 a 100 e combina critérios eliminatórios (finalidade, cidade, tipo e
faixa de preço com tolerância) e critérios de afinidade (bairro, quartos, vagas,
características e piscina).
"""
from __future__ import annotations

import builtins
from dataclasses import dataclass, field
from decimal import Decimal

from django.conf import settings
from django.db.models import Q

from apps.properties.models import Property

PRICE_TOLERANCE = Decimal("0.10")  # aceita até 10% acima do teto / abaixo do piso


@dataclass
class Match:
    property: Property
    intent: object
    score: int
    reasons: list[str] = field(default_factory=list)

    @builtins.property
    def reasons_text(self) -> str:
        return " • ".join(self.reasons)


def _norm(text: str) -> str:
    import unicodedata

    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    return text.strip().lower()


def score(intent, prop: Property) -> Match | None:
    """Calcula a compatibilidade; retorna None se algum critério eliminatório falhar."""
    reasons: list[str] = []
    if prop.purpose != intent.purpose:
        return None
    if intent.city and _norm(prop.city) != _norm(intent.city):
        return None
    if intent.property_type and prop.property_type != intent.property_type:
        return None
    if intent.max_price and prop.price > intent.max_price * (1 + PRICE_TOLERANCE):
        return None
    if intent.min_price and prop.price < intent.min_price * (1 - PRICE_TOLERANCE):
        return None

    points = 0
    # Preço (30)
    within_max = not intent.max_price or prop.price <= intent.max_price
    within_min = not intent.min_price or prop.price >= intent.min_price
    if within_max and within_min:
        points += 30
        reasons.append("preço dentro da faixa")
    else:
        points += 15
        reasons.append("preço próximo da faixa")
    # Tipo e cidade (15)
    points += 15
    # Bairro (20)
    wanted = [_norm(n) for n in intent.neighborhood_list]
    if not wanted:
        points += 10
    elif _norm(prop.neighborhood) in wanted or any(w and w in _norm(prop.neighborhood) for w in wanted):
        points += 20
        reasons.append(f"bairro {prop.neighborhood}")
    # Quartos (15)
    if prop.bedrooms >= intent.bedrooms:
        points += 15
        if intent.bedrooms:
            reasons.append(f"{prop.bedrooms} quartos")
    elif prop.bedrooms == intent.bedrooms - 1:
        points += 5
    # Vagas (10)
    if prop.parking_spaces >= intent.parking_spaces:
        points += 10
        if intent.parking_spaces:
            reasons.append(f"{prop.parking_spaces} vaga(s)")
    # Características (10) + piscina
    wanted_features = set(intent.features.values_list("pk", flat=True)) if intent.pk else set()
    if wanted_features:
        have = set(f.pk for f in prop.features.all())
        ratio = len(wanted_features & have) / len(wanted_features)
        points += round(10 * ratio)
        if ratio:
            reasons.append(f"{len(wanted_features & have)}/{len(wanted_features)} características")
    else:
        points += 5
    if intent.wants_pool:
        if prop.has_pool:
            reasons.append("piscina")
        else:
            points -= 10
    return Match(property=prop, intent=intent, score=max(0, min(100, points)), reasons=reasons)


def _candidate_properties(intent):
    qs = Property.objects.available().filter(purpose=intent.purpose).prefetch_related("features", "photos")
    if intent.city:
        qs = qs.filter(city__iexact=intent.city)
    if intent.property_type:
        qs = qs.filter(property_type=intent.property_type)
    if intent.max_price:
        qs = qs.filter(price__lte=intent.max_price * (1 + PRICE_TOLERANCE))
    if intent.min_price:
        qs = qs.filter(price__gte=intent.min_price * (1 - PRICE_TOLERANCE))
    return qs


def matching_properties(intent, *, min_score: int | None = None, limit: int = 20) -> list[Match]:
    min_score = settings.MATCH_MIN_SCORE if min_score is None else min_score
    results = [m for p in _candidate_properties(intent) if (m := score(intent, p)) and m.score >= min_score]
    results.sort(key=lambda m: (-m.score, m.property.price))
    return results[:limit]


def matching_intents(prop: Property, *, min_score: int | None = None) -> list[Match]:
    from .models import BuyIntent

    min_score = settings.MATCH_MIN_SCORE if min_score is None else min_score
    qs = BuyIntent.objects.filter(is_active=True, purpose=prop.purpose).filter(
        Q(city__iexact=prop.city) | Q(city="")).filter(
        Q(property_type="") | Q(property_type=prop.property_type)).prefetch_related("features")
    results = [m for i in qs if (m := score(i, prop)) and m.score >= min_score]
    results.sort(key=lambda m: -m.score)
    return results


def notify_matches_for_property(prop: Property) -> int:
    """Chamado quando um imóvel é publicado: registra compatibilidades e avisa a equipe."""
    from apps.notifications.services import notify_admins, notify_broker

    from .models import PropertyMatch

    created = 0
    for m in matching_intents(prop):
        _, is_new = PropertyMatch.objects.get_or_create(
            intent=m.intent, property=prop, defaults={"score": m.score, "reasons": m.reasons_text[:255]})
        if not is_new:
            continue
        created += 1
        broker = m.intent.broker or prop.broker
        notify_broker(
            broker, "Imóvel compatível com interessado",
            f"{prop.code} tem {m.score}% de compatibilidade com {m.intent.name} ({m.intent.protocol}).",
            url=f"/painel/captacao/quero-comprar/{m.intent.pk}/", category="match", email=False,
        )
    if created:
        notify_admins("Novas compatibilidades encontradas",
                      f"{created} interessado(s) compatível(is) com o imóvel {prop.code}.",
                      url=f"/painel/imoveis/{prop.pk}/", category="match")
    return created

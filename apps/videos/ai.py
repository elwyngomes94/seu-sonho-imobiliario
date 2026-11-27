"""Textos do vídeo: chamada e destaques.

Com ANTHROPIC_API_KEY configurada, a IA (Claude) escreve a chamada e os destaques a partir dos dados
do imóvel. Sem a chave, usa regras a partir das características cadastradas.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request

logger = logging.getLogger(__name__)
API_URL = "https://api.anthropic.com/v1/messages"


def rule_based(prop) -> tuple[str, list[str]]:
    h: list[str] = []
    if prop.bedrooms:
        txt = f"{prop.bedrooms} quarto{'s' if prop.bedrooms > 1 else ''}"
        if prop.suites:
            txt += f", {prop.suites} suíte{'s' if prop.suites > 1 else ''}"
        h.append(txt)
    area = prop.main_area
    if area:
        h.append(f"{area:.0f} m² {'construídos' if prop.built_area else 'de área'}")
    if prop.parking_spaces:
        h.append(f"{prop.parking_spaces} vaga{'s' if prop.parking_spaces > 1 else ''} de garagem")
    if prop.has_pool:
        h.append("Piscina")
    if prop.is_furnished:
        h.append("Mobiliado")
    for f in list(prop.features.all())[:3]:
        h.append(f.name)
    if prop.accepts_financing:
        h.append("Aceita financiamento")
    headline = f"{prop.get_property_type_display()} em {prop.neighborhood}"
    return headline, h[:6] or [prop.get_property_type_display()]


def ai_captions(prop) -> tuple[str, list[str]] | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    data = {
        "tipo": prop.get_property_type_display(), "finalidade": prop.get_purpose_display(),
        "bairro": prop.neighborhood, "cidade": prop.city, "quartos": prop.bedrooms, "suites": prop.suites,
        "banheiros": prop.bathrooms, "vagas": prop.parking_spaces, "area_m2": float(prop.main_area or 0),
        "piscina": prop.has_pool, "mobiliado": prop.is_furnished,
        "caracteristicas": [f.name for f in prop.features.all()], "titulo": prop.title,
        "descricao": prop.description[:1200],
    }
    prompt = (
        "Você escreve textos curtos para um vídeo vertical de anúncio imobiliário (Reels/Status), em português do "
        "Brasil, tom elegante e direto, sem exageros nem informações que não estejam nos dados. Responda SOMENTE "
        'com JSON no formato {"headline": "...", "highlights": ["...", ...]}. headline: até 40 caracteres. '
        "highlights: de 4 a 6 itens, cada um com até 30 caracteres, destacando o que mais valoriza o imóvel. "
        "Não inclua preço.\n\nDados do imóvel:\n" + json.dumps(data, ensure_ascii=False)
    )
    body = json.dumps({
        "model": os.environ.get("AI_MODEL", "claude-haiku-5-5"), "max_tokens": 400,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(API_URL, data=body, method="POST", headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            out = json.loads(resp.read())
        text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
        text = text[text.find("{"): text.rfind("}") + 1]
        parsed = json.loads(text)
        headline = str(parsed.get("headline", ""))[:40].strip()
        highlights = [str(x)[:30].strip() for x in parsed.get("highlights", []) if str(x).strip()][:6]
        if headline and highlights:
            return headline, highlights
    except Exception:
        logger.exception("Falha ao gerar textos com IA para %s", prop.code)
    return None


def captions(prop) -> tuple[str, list[str], bool]:
    ai = ai_captions(prop)
    if ai:
        return ai[0], ai[1], True
    headline, highlights = rule_based(prop)
    return headline, highlights, False

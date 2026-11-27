"""Filtros e tags de template do projeto."""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

_JSON_ESCAPES = {ord(">"): "\\u003E", ord("<"): "\\u003C", ord("&"): "\\u0026"}


@register.filter
def brl(value, decimals: int = 0) -> str:
    """Formata como moeda brasileira: R$ 1.250.000"""
    if value in (None, ""):
        return "Sob consulta"
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return str(value)
    formatted = f"{number:,.{int(decimals)}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


@register.filter
def area(value) -> str:
    if value in (None, ""):
        return "—"
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return str(value)
    text = f"{number:,.0f}".replace(",", ".") if number == number.to_integral() else \
        f"{number:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} m²"


@register.filter
def attr(obj, path: str):
    """Resolve atributos encadeados (ex.: "broker.full_name") e usa get_FOO_display."""
    value = obj
    for part in path.split("."):
        if value is None:
            return ""
        display = getattr(value, f"get_{part}_display", None)
        if callable(display):
            value = display()
            continue
        value = getattr(value, part, "")
        if callable(value) and not hasattr(value, "all"):
            value = value()
    return value


@register.filter
def urlquote(value) -> str:
    return quote(str(value or ""), safe="")


@register.filter
def whatsapp_url(phone, text: str = "") -> str:
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if digits and not digits.startswith("55") and len(digits) <= 11:
        digits = "55" + digits
    url = f"https://wa.me/{digits}"
    if text:
        url += f"?text={quote(text)}"
    return url


@register.simple_tag
def ld_json(data) -> str:
    """Gera <script type="application/ld+json"> com escape seguro contra XSS."""
    payload = json.dumps(data, ensure_ascii=False, default=str).translate(_JSON_ESCAPES)
    return format_html('<script type="application/ld+json">{}</script>', mark_safe(payload))


@register.simple_tag(takes_context=True)
def query_transform(context, **kwargs) -> str:
    """Mantém filtros da URL ao trocar página/ordenação."""
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        if value in (None, ""):
            query.pop(key, None)
        else:
            query[key] = value
    return query.urlencode()


@register.filter
def stars(value) -> str:
    try:
        n = max(0, min(5, int(value)))
    except (TypeError, ValueError):
        n = 5
    return "★" * n + "☆" * (5 - n)


@register.filter
def initials(name) -> str:
    parts = [p for p in str(name or "").split() if p]
    if not parts:
        return "?"
    return (parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")).upper()


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.filter
def pct(value, total) -> int:
    try:
        return round(float(value) / float(total) * 100) if float(total) else 0
    except (TypeError, ValueError, ZeroDivisionError):
        return 0

"""Captação automática das fotos do imóvel e geração do vídeo."""
from __future__ import annotations

import hashlib
import io
import logging

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image

from apps.core.templatetags.ssi import brl

from . import ai, generator
from .models import PropertyVideo

logger = logging.getLogger(__name__)


def signature(prop) -> str:
    """Muda quando fotos, preço ou dados principais mudam (indica vídeo desatualizado)."""
    photos = ",".join(f"{p.pk}:{p.order}:{int(p.is_cover)}" for p in prop.photos.all())
    raw = f"{photos}|{prop.price}|{prop.title}|{prop.status}|{prop.broker_id}"
    return hashlib.sha1(raw.encode()).hexdigest()


def is_outdated(prop) -> bool:
    video = PropertyVideo.objects.filter(property=prop).first()
    return video is None or not video.is_ready or video.signature != signature(prop)


def _load_photos(prop) -> list[Image.Image]:
    images = []
    for photo in list(prop.photos.all())[:12]:  # capa primeiro (ordenação do modelo)
        try:
            with photo.image.open("rb") as fh:
                img = Image.open(io.BytesIO(fh.read()))
                img.load()
            images.append(img.convert("RGB"))
        except Exception:
            logger.warning("Foto %s do imóvel %s não pôde ser lida", photo.pk, prop.code)
    return images


def _spec(prop, headline: str, highlights: list[str]) -> generator.VideoSpec:
    from apps.core.models import SiteSettings

    site = SiteSettings.load()
    price = brl(prop.price) + ("/mês" if prop.is_rent else "")
    bits = []
    if prop.bedrooms:
        bits.append(f"{prop.bedrooms} quarto{'s' if prop.bedrooms > 1 else ''}")
    if prop.bathrooms:
        bits.append(f"{prop.bathrooms} banheiro{'s' if prop.bathrooms > 1 else ''}")
    if prop.parking_spaces:
        bits.append(f"{prop.parking_spaces} vaga{'s' if prop.parking_spaces > 1 else ''}")
    if prop.main_area:
        bits.append(f"{prop.main_area:.0f} m²")
    broker = prop.broker
    host = settings.SITE_URL.replace("https://", "").replace("http://", "")
    return generator.VideoSpec(
        photos=_load_photos(prop), headline=headline, highlights=highlights,
        purpose="PARA ALUGAR" if prop.is_rent else "À VENDA", price=price, code=prop.code, specs=" • ".join(bits),
        location=f"{prop.neighborhood}, {prop.city}/{prop.state}",
        broker=broker.full_name if broker else site.company_name,
        contact=(broker.whatsapp_number if broker else site.phone) or "",
        url=f"{host}/i/{prop.code}", brand=site.company_name, slogan=site.slogan,
    )


def generate_for_property(prop, *, force: bool = False) -> PropertyVideo:
    """Gera (ou atualiza) o vídeo do imóvel. Não regera se nada mudou, salvo force=True."""
    video, _ = PropertyVideo.objects.get_or_create(property=prop)
    sig = signature(prop)
    if not force and video.is_ready and video.signature == sig:
        return video
    video.status = PropertyVideo.Status.PENDING
    video.error = ""
    video.save(update_fields=["status", "error", "updated_at"])
    try:
        headline, highlights, used_ai = ai.captions(prop)
        mp4, poster, duration, used = generator.render(_spec(prop, headline, highlights))
    except Exception as exc:
        logger.exception("Falha ao gerar vídeo do imóvel %s", prop.code)
        video.status = PropertyVideo.Status.FAILED
        video.error = str(exc)[:1000]
        video.save(update_fields=["status", "error", "updated_at"])
        return video
    old = [f.name for f in (video.file, video.poster) if f]
    video.file.save(f"{prop.code.lower()}.mp4", ContentFile(mp4), save=False)
    video.poster.save(f"{prop.code.lower()}-capa.jpg", ContentFile(poster), save=False)
    video.headline, video.highlights, video.ai_captions = headline, highlights, used_ai
    video.duration, video.photos_used, video.signature = round(duration, 1), used, sig
    video.status = PropertyVideo.Status.READY
    video.save()
    for name in old:
        if name not in (video.file.name, video.poster.name):
            video.file.storage.delete(name)
    return video

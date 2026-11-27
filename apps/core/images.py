"""Otimização de imagens: redimensiona, corrige orientação e gera miniaturas WEBP."""
from __future__ import annotations

import io
import os
import uuid

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

FULL_MAX = 2400   # alta resolução para a galeria
THUMB_MAX = 800   # cards e listagens


def _to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA", "P"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return img.convert("RGB") if img.mode != "RGB" else img


def optimize(fileobj, max_side: int, fmt: str = "WEBP", quality: int = 82) -> ContentFile:
    fileobj.seek(0)
    img = Image.open(fileobj)
    img = ImageOps.exif_transpose(img)  # corrige rotação de fotos de celular e remove EXIF
    img = _to_rgb(img)
    img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    img.save(buffer, format=fmt, quality=quality, method=4 if fmt == "WEBP" else 0, optimize=True)
    ext = "webp" if fmt == "WEBP" else "jpg"
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.{ext}")


def process_photo(instance, image_field: str = "image", thumb_field: str | None = "thumbnail") -> bool:
    """Otimiza a imagem principal e gera a miniatura. Retorna True se alterou algo."""
    field = getattr(instance, image_field)
    # Só processa arquivos recém-enviados (ainda não gravados no storage).
    if not field or getattr(field, "_committed", True):
        return False
    try:
        full = optimize(field.file, FULL_MAX, quality=86)
        thumb = optimize(field.file, THUMB_MAX, quality=78) if thumb_field else None
    except Exception:  # imagem corrompida já é barrada no validador; aqui apenas não otimiza
        return False
    field.save(full.name, full, save=False)
    if thumb_field and thumb is not None:
        getattr(instance, thumb_field).save(thumb.name, thumb, save=False)
    return True


def unique_upload_path(prefix: str, filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    return f"{prefix}/{uuid.uuid4().hex}{ext}"

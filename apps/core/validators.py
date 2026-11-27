"""Validação de arquivos enviados (tamanho, extensão e conteúdo real)."""
from __future__ import annotations

import os

from django.conf import settings
from django.core.exceptions import ValidationError

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DOCUMENT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".doc", ".docx", ".odt"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}

# Assinaturas mínimas (magic bytes) para impedir arquivos disfarçados.
_SIGNATURES = {
    ".pdf": [b"%PDF"],
    ".png": [b"\x89PNG"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
    ".webp": [b"RIFF"],
    ".docx": [b"PK\x03\x04"],
    ".odt": [b"PK\x03\x04"],
    ".doc": [b"\xd0\xcf\x11\xe0"],
}


def _ext(f) -> str:
    return os.path.splitext(getattr(f, "name", "") or "")[1].lower()


def _check_size(f, max_mb: int) -> None:
    size = getattr(f, "size", 0) or 0
    if size > max_mb * 1024 * 1024:
        raise ValidationError(f"O arquivo excede o limite de {max_mb} MB.")


def _check_signature(f, ext: str) -> None:
    signatures = _SIGNATURES.get(ext)
    if not signatures or not hasattr(f, "read"):
        return
    pos = f.tell() if hasattr(f, "tell") else 0
    try:
        f.seek(0)
        head = f.read(8)
    finally:
        f.seek(pos)
    if not any(head.startswith(sig) for sig in signatures):
        raise ValidationError("O conteúdo do arquivo não corresponde à extensão informada.")


def validate_image_file(f) -> None:
    ext = _ext(f)
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError("Envie imagens nos formatos JPG, PNG ou WEBP.")
    _check_size(f, settings.MAX_IMAGE_UPLOAD_MB)
    _check_signature(f, ext)


def validate_document_file(f) -> None:
    ext = _ext(f)
    if ext not in DOCUMENT_EXTENSIONS:
        raise ValidationError("Formatos aceitos: PDF, JPG, PNG, DOC, DOCX ou ODT.")
    _check_size(f, settings.MAX_DOCUMENT_UPLOAD_MB)
    _check_signature(f, ext)


def validate_video_file(f) -> None:
    ext = _ext(f)
    if ext not in VIDEO_EXTENSIONS:
        raise ValidationError("Formatos de vídeo aceitos: MP4, WEBM ou MOV.")
    _check_size(f, settings.MAX_VIDEO_UPLOAD_MB)


def only_digits(value: str | None) -> str:
    return "".join(ch for ch in (value or "") if ch.isdigit())


def validate_phone(value: str) -> None:
    digits = only_digits(value)
    if len(digits) < 10 or len(digits) > 13:
        raise ValidationError("Informe um telefone válido com DDD.")


def validate_cep(value: str) -> None:
    if value and len(only_digits(value)) != 8:
        raise ValidationError("CEP deve conter 8 dígitos.")

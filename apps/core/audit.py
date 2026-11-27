"""Registro de atividades administrativas."""
from __future__ import annotations

from .models import ActivityLog


def client_ip(request) -> str | None:
    if request is None:
        return None
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def log_activity(request, action: str, obj=None, description: str = "") -> ActivityLog:
    user = getattr(request, "user", None)
    return ActivityLog.objects.create(
        user=user if user is not None and user.is_authenticated else None,
        action=action,
        model_label=obj._meta.verbose_name if obj is not None else "",
        object_id=str(getattr(obj, "pk", "") or ""),
        object_repr=str(obj)[:255] if obj is not None else "",
        description=description,
        ip_address=client_ip(request),
    )

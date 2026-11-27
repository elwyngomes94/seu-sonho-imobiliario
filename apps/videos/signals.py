"""Gera o vídeo automaticamente quando o imóvel é publicado."""
import logging

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.properties.models import Property

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Property)
def auto_video_on_publish(sender, instance: Property, update_fields=None, **kwargs):
    if not getattr(settings, "AUTO_VIDEO_ON_PUBLISH", True):
        return
    if update_fields and set(update_fields) <= {"code", "slug", "views_count", "is_featured", "updated_at"}:
        return
    if instance.status != Property.Status.PUBLISHED:
        return
    previous = getattr(instance, "_previous_status", None)
    if previous == Property.Status.PUBLISHED:
        return  # já estava publicado; atualizações usam o botão "Atualizar vídeo"

    def _run():
        from .services import generate_for_property

        try:
            if instance.photos.exists():
                generate_for_property(instance)
        except Exception:
            logger.exception("Vídeo automático falhou para %s", instance.pk)

    transaction.on_commit(_run)

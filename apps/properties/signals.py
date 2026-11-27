"""Reações a mudanças de status de imóveis."""
import logging

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Property

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=Property)
def remember_previous_status(sender, instance: Property, **kwargs):
    if instance.pk:
        instance._previous_status = (
            Property.objects.filter(pk=instance.pk).values_list("status", flat=True).first()
        )
    else:
        instance._previous_status = None


@receiver(post_save, sender=Property)
def on_status_change(sender, instance: Property, created: bool, update_fields=None, **kwargs):
    if update_fields and set(update_fields) <= {"code", "slug", "views_count"}:
        return
    previous = getattr(instance, "_previous_status", None)
    current = instance.status
    if previous == current:
        return

    def _after_commit():
        from apps.notifications.services import notify_admins

        try:
            if current == Property.Status.PENDING:
                notify_admins(
                    "Imóvel aguardando aprovação",
                    f"{instance.code} — {instance.title} foi enviado para aprovação.",
                    url=f"/painel/imoveis/{instance.pk}/editar/",
                    category="property",
                )
            if current == Property.Status.PUBLISHED and previous not in Property.PUBLIC_STATUSES:
                from apps.leads.matching import notify_matches_for_property

                notify_matches_for_property(instance)
        except Exception:  # notificações nunca devem impedir o salvamento do imóvel
            logger.exception("Falha ao processar notificações do imóvel %s", instance.pk)

    transaction.on_commit(_after_commit)

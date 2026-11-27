from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views import View

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.permissions import BrokerScopedMixin
from apps.properties.models import Property

from .services import generate_for_property


class GenerateVideoView(BrokerScopedMixin, View):
    def post(self, request, pk):
        prop = get_object_or_404(self.scope(Property.objects.prefetch_related("photos", "features")), pk=pk)
        if not prop.photos.exists():
            messages.error(request, "Cadastre fotos no imóvel antes de gerar o vídeo.")
            return redirect("panel_properties:detail", pk=pk)
        video = generate_for_property(prop, force=True)
        if video.is_ready:
            log_activity(request, ActivityLog.Action.UPDATE, prop, "Vídeo automático gerado")
            messages.success(request, f"Vídeo gerado com {video.photos_used} fotos ({video.duration:.0f} s).")
        else:
            messages.error(request, f"Não foi possível gerar o vídeo: {video.error[:200]}")
        return redirect(f"/painel/imoveis/{pk}/#video")

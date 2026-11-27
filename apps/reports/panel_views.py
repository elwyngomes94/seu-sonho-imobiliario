import csv

from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views import View
from django.views.generic import TemplateView

from apps.appointments.models import Appointment
from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.permissions import AdminRequiredMixin, PanelAccessMixin
from apps.notifications.models import Notification

from . import services


class DashboardView(PanelAccessMixin, TemplateView):
    template_name = "panel/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        broker = None if self.is_admin else self.broker
        ctx["kpis"] = services.kpis(broker)
        ctx["charts"] = services.charts(broker)
        appts = Appointment.objects.filter(date__gte=timezone.localdate(),
                                           status__in=Appointment.ACTIVE_STATUSES)
        if broker is not None:
            appts = appts.filter(broker=broker)
        ctx["upcoming"] = appts.select_related("property", "broker").order_by("date", "time")[:8]
        ctx["most_viewed"] = services.most_viewed(6, broker)
        ctx["recent_notifications"] = Notification.objects.filter(recipient=self.request.user)[:6]
        return ctx


class DashboardDataView(PanelAccessMixin, View):
    """Atualização periódica dos indicadores (tempo real) sem recarregar a página."""

    def get(self, request):
        broker = None if self.is_admin else self.broker
        return JsonResponse({"kpis": services.kpis(broker), "charts": services.charts(broker),
                             "updated_at": timezone.localtime().strftime("%H:%M:%S")})


class ReportsView(AdminRequiredMixin, TemplateView):
    template_name = "panel/reports.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        try:
            year = int(self.request.GET.get("ano", ""))
        except ValueError:
            year = timezone.localdate().year
        ctx["performance"] = services.broker_performance()
        ctx["most_viewed"] = services.most_viewed(15)
        ctx["financial"] = services.financial_summary(year)
        ctx["charts"] = services.charts()
        ctx["years"] = list(range(timezone.localdate().year, timezone.localdate().year - 5, -1))
        return ctx


class ExportCSVView(AdminRequiredMixin, View):
    """Exportações em CSV (abre no Excel/Planilhas)."""

    def get(self, request, kind):
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{kind}-{timezone.localdate():%Y%m%d}.csv"'
        response.write("﻿")  # BOM para acentuação correta no Excel
        writer = csv.writer(response, delimiter=";")
        if kind == "corretores":
            writer.writerow(["Corretor", "CRECI", "Imóveis ativos", "Clientes", "Visitas realizadas", "Propostas",
                             "Vendas", "Perdidos", "Conversão %", "Volume aceito (R$)"])
            for r in services.broker_performance():
                b = r["broker"]
                writer.writerow([b.full_name, b.creci, r["properties"], r["clients"], r["visits_done"],
                                 r["proposals"], r["won"], r["lost"], r["conversion"], r["volume"]])
        elif kind == "imoveis":
            from apps.properties.models import Property

            writer.writerow(["Código", "Título", "Tipo", "Finalidade", "Valor", "Bairro", "Cidade", "Status",
                             "Corretor", "Visualizações", "Cadastrado em"])
            for p in Property.objects.select_related("broker").order_by("code"):
                writer.writerow([p.code, p.title, p.get_property_type_display(), p.get_purpose_display(), p.price,
                                 p.neighborhood, p.city, p.get_status_display(), p.broker or "", p.views_count,
                                 timezone.localtime(p.created_at).strftime("%d/%m/%Y")])
        elif kind == "visitas":
            writer.writerow(["Data", "Hora", "Imóvel", "Interessado", "Telefone", "Corretor", "Status"])
            for a in Appointment.objects.select_related("property", "broker").order_by("-date", "-time")[:5000]:
                writer.writerow([a.date.strftime("%d/%m/%Y"), a.time.strftime("%H:%M"), a.property.code, a.name,
                                 a.phone, a.broker or "", a.get_status_display()])
        else:
            return HttpResponse("Relatório inválido.", status=404)
        log_activity(request, ActivityLog.Action.EXPORT, None, f"Exportação CSV: {kind}")
        return response

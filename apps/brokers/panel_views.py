from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.panel_views import GenericFormMixin, GenericListMixin
from apps.core.permissions import AdminRequiredMixin, AuditDeleteMixin, AuditMixin, BrokerScopedMixin, PanelAccessMixin

from .forms import BrokerForm, BrokerProfileForm, BrokerTimeOffForm
from .models import Broker, BrokerTimeOff


class BrokerListView(AdminRequiredMixin, ListView):
    model = Broker
    template_name = "panel/brokers/list.html"
    context_object_name = "brokers"

    def get_queryset(self):
        qs = Broker.objects.select_related("user").annotate(
            n_properties=Count("properties", distinct=True),
            n_published=Count("properties", filter=Q(properties__status="published"), distinct=True),
            n_clients=Count("clients", distinct=True),
        )
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(full_name__icontains=q) | Q(creci__icontains=q) | Q(region__icontains=q))
        return qs


class BrokerFormBase(AdminRequiredMixin, AuditMixin, GenericFormMixin):
    model = Broker
    form_class = BrokerForm
    success_url = reverse_lazy("panel_brokers:list")
    back_url_name = "panel_brokers:list"


class BrokerCreateView(BrokerFormBase, CreateView):
    page_title = "Novo corretor"


class BrokerUpdateView(BrokerFormBase, UpdateView):
    page_title = "Editar corretor"


class BrokerDetailView(PanelAccessMixin, DetailView):
    model = Broker
    template_name = "panel/brokers/detail.html"
    context_object_name = "broker_obj"

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not self.is_admin and obj != self.broker:
            raise PermissionDenied
        return obj

    def get_context_data(self, **kwargs):
        from apps.reports.services import broker_performance

        ctx = super().get_context_data(**kwargs)
        b = self.object
        ctx["properties"] = b.properties.order_by("-updated_at")[:12]
        ctx["perf"] = next((row for row in broker_performance() if row["broker"].pk == b.pk), None)
        ctx["time_off"] = b.time_off.all()[:10]
        return ctx


class MyProfileView(PanelAccessMixin, AuditMixin, GenericFormMixin, UpdateView):
    model = Broker
    form_class = BrokerProfileForm
    page_title = "Meu perfil de corretor"
    success_url = reverse_lazy("panel_brokers:my_profile")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and self.broker is None:
            messages.info(request, "Seu usuário não está vinculado a um corretor.")
            return redirect("panel_reports:dashboard")
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return self.broker


class TimeOffListView(BrokerScopedMixin, GenericListMixin, ListView):
    model = BrokerTimeOff
    page_title = "Indisponibilidades para visitas"
    columns = [("Corretor", "broker"), ("Início", "start"), ("Fim", "end"), ("Motivo", "reason")]
    create_url_name = "panel_brokers:timeoff_create"
    delete_url_name = "panel_brokers:timeoff_delete"

    def get_queryset(self):
        return super().get_queryset().select_related("broker")


class TimeOffCreateView(BrokerScopedMixin, AuditMixin, GenericFormMixin, CreateView):
    model = BrokerTimeOff
    form_class = BrokerTimeOffForm
    page_title = "Registrar indisponibilidade"
    success_url = reverse_lazy("panel_brokers:timeoff")
    back_url_name = "panel_brokers:timeoff"

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        if not self.is_admin:
            form.fields["broker"].queryset = Broker.objects.filter(pk=getattr(self.broker, "pk", None))
            form.fields["broker"].initial = self.broker
        return form


class TimeOffDeleteView(BrokerScopedMixin, AuditDeleteMixin, DeleteView):
    model = BrokerTimeOff
    template_name = "panel/confirm_delete.html"
    success_url = reverse_lazy("panel_brokers:timeoff")

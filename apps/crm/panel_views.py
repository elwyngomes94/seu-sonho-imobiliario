from django.contrib import messages
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, TemplateView, UpdateView

from apps.core.panel_views import GenericFormMixin
from apps.core.permissions import AuditMixin, BrokerScopedMixin

from .forms import InteractionForm, OpportunityForm
from .models import Opportunity
from .services import funnel_summary, move_to_stage


class PipelineView(BrokerScopedMixin, TemplateView):
    """Funil de vendas em quadro Kanban."""

    template_name = "panel/crm/pipeline.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        qs = self.scope(Opportunity.objects.select_related("client", "property", "broker"))
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(client__name__icontains=q) | Q(title__icontains=q) | Q(property__code__icontains=q))
        if self.request.GET.get("broker") and self.is_admin:
            qs = qs.filter(broker_id=self.request.GET["broker"])
        columns = []
        for value, label in Opportunity.Stage.choices:
            items = qs.filter(stage=value).order_by("-updated_at")
            if value in Opportunity.CLOSED_STAGES:
                items = items[:30]
            columns.append({"value": value, "label": label, "items": items})
        ctx["columns"] = columns
        ctx["summary"] = funnel_summary(self.scope(Opportunity.objects.all()))
        ctx["stages"] = Opportunity.Stage.choices
        if self.is_admin:
            from apps.brokers.models import Broker

            ctx["brokers"] = Broker.objects.active()
        return ctx


class OpportunityDetailView(BrokerScopedMixin, DetailView):
    model = Opportunity
    template_name = "panel/crm/opportunity_detail.html"
    context_object_name = "opp"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["interactions"] = self.object.client.interactions.select_related("created_by")[:50]
        ctx["interaction_form"] = InteractionForm()
        ctx["stages"] = Opportunity.Stage.choices
        return ctx


class OpportunityFormBase(BrokerScopedMixin, AuditMixin, GenericFormMixin):
    model = Opportunity
    form_class = OpportunityForm
    back_url_name = "panel_crm:pipeline"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(broker=self.broker, is_admin=self.is_admin)
        return kwargs

    def form_valid(self, form):
        if not self.is_admin:
            form.instance.broker = self.broker
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("panel_crm:detail", args=[self.object.pk])


class OpportunityCreateView(OpportunityFormBase, CreateView):
    page_title = "Nova oportunidade"

    def get_initial(self):
        initial = super().get_initial()
        if self.request.GET.get("client"):
            initial["client"] = self.request.GET["client"]
        return initial


class OpportunityUpdateView(OpportunityFormBase, UpdateView):
    page_title = "Editar oportunidade"


class MoveStageView(BrokerScopedMixin, View):
    """Move a oportunidade de etapa — usado pelo arrastar-e-soltar do Kanban e por formulários."""

    def post(self, request, pk):
        opp = get_object_or_404(self.scope(Opportunity.objects.all()), pk=pk)
        stage = request.POST.get("stage", "")
        if stage not in Opportunity.STAGE_ORDER:
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"ok": False, "error": "Etapa inválida"}, status=400)
            messages.error(request, "Etapa inválida.")
            return redirect("panel_crm:pipeline")
        move_to_stage(opp, stage, user=request.user, lost_reason=request.POST.get("lost_reason", ""))
        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": True, "stage": opp.stage, "label": opp.get_stage_display()})
        messages.success(request, f"Oportunidade movida para “{opp.get_stage_display()}”.")
        if request.POST.get("next_url") == "detail":
            return HttpResponseRedirect(reverse("panel_crm:detail", args=[pk]))
        return HttpResponseRedirect(reverse("panel_crm:pipeline"))


class AddInteractionView(BrokerScopedMixin, View):
    def post(self, request, pk):
        opp = get_object_or_404(self.scope(Opportunity.objects.select_related("client")), pk=pk)
        form = InteractionForm(request.POST)
        if form.is_valid():
            inter = form.save(commit=False)
            inter.client = opp.client
            inter.opportunity = opp
            inter.broker = opp.broker
            inter.created_by = request.user
            inter.save()
            opp.save(update_fields=["updated_at"])
            if opp.stage == Opportunity.Stage.NEW:
                move_to_stage(opp, Opportunity.Stage.FIRST_CONTACT, user=request.user)
            messages.success(request, "Atendimento registrado.")
        else:
            messages.error(request, "Descreva o atendimento.")
        return redirect("panel_crm:detail", pk=pk)

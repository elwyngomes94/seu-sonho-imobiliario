from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import DetailView, ListView, UpdateView

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.panel_views import GenericFormMixin
from apps.core.permissions import AdminRequiredMixin, AuditMixin, BrokerScopedMixin

from . import services
from .forms import BuyIntentPanelForm, SellStatusForm
from .matching import matching_properties
from .models import BuyIntent, ContactRequest, PropertyMatch, SellRequest


# --------------------------------------------------------------------------- contatos
class ContactListView(BrokerScopedMixin, ListView):
    model = ContactRequest
    template_name = "panel/leads/contacts.html"
    context_object_name = "contacts"
    paginate_by = 30

    def get_queryset(self):
        qs = super().get_queryset().select_related("property", "client", "broker")
        if self.request.GET.get("pending") == "1":
            qs = qs.filter(handled=False)
        return qs


class ContactHandledView(BrokerScopedMixin, View):
    def post(self, request, pk):
        c = get_object_or_404(self.scope(ContactRequest.objects.all()), pk=pk)
        c.handled = not c.handled
        c.save(update_fields=["handled", "updated_at"])
        return redirect(reverse("panel_leads:contacts") + ("?pending=1" if request.POST.get("pending") else ""))


# --------------------------------------------------------------------------- quero vender
class SellListView(BrokerScopedMixin, ListView):
    model = SellRequest
    template_name = "panel/leads/sell_list.html"
    context_object_name = "requests"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("broker").annotate(n_photos=Count("photos"))
        g = self.request.GET
        if g.get("status") in SellRequest.Status.values:
            qs = qs.filter(status=g["status"])
        if g.get("q"):
            q = g["q"]
            qs = qs.filter(Q(protocol__icontains=q) | Q(name__icontains=q) | Q(neighborhood__icontains=q)
                           | Q(city__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = SellRequest.Status.choices
        return ctx


class SellDetailView(BrokerScopedMixin, DetailView):
    model = SellRequest
    template_name = "panel/leads/sell_detail.html"
    context_object_name = "req"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        r = self.object
        ctx["form"] = SellStatusForm(initial={"status": r.status, "broker": r.broker,
                                              "evaluation_at": r.evaluation_at})
        ctx["events"] = r.events.select_related("user")
        return ctx


class SellUpdateView(BrokerScopedMixin, View):
    def post(self, request, pk):
        req = get_object_or_404(self.scope(SellRequest.objects.all()), pk=pk)
        form = SellStatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Verifique os dados informados.")
            return redirect("panel_leads:sell_detail", pk=pk)
        d = form.cleaned_data
        broker = d.get("broker") if self.is_admin else None
        if d.get("evaluation_at"):
            req.evaluation_at = d["evaluation_at"]
        services.update_sell_status(req, d["status"], user=request.user, note=d.get("note", ""), broker=broker)
        log_activity(request, ActivityLog.Action.STATUS, req, req.get_status_display())
        messages.success(request, "Atendimento atualizado.")
        return redirect("panel_leads:sell_detail", pk=pk)


class SellConvertView(AdminRequiredMixin, View):
    def post(self, request, pk):
        req = get_object_or_404(SellRequest, pk=pk)
        prop = services.convert_to_property(req, request.user)
        log_activity(request, ActivityLog.Action.CREATE, prop, f"Convertido da captação {req.protocol}")
        messages.success(request, f"Imóvel {prop.code} criado com os dados e fotos da solicitação. "
                                  "Revise, complete e publique.")
        return redirect("panel_properties:edit", pk=prop.pk)


# --------------------------------------------------------------------------- quero comprar
class BuyListView(BrokerScopedMixin, ListView):
    model = BuyIntent
    template_name = "panel/leads/buy_list.html"
    context_object_name = "intents"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("broker").annotate(n_matches=Count("matches"))
        g = self.request.GET
        if g.get("active", "1") == "1":
            qs = qs.filter(is_active=True)
        if g.get("q"):
            q = g["q"]
            qs = qs.filter(Q(protocol__icontains=q) | Q(name__icontains=q) | Q(city__icontains=q)
                           | Q(neighborhoods__icontains=q))
        return qs


class BuyDetailView(BrokerScopedMixin, DetailView):
    model = BuyIntent
    template_name = "panel/leads/buy_detail.html"
    context_object_name = "intent"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["matches"] = matching_properties(self.object, min_score=40)
        ctx["recorded"] = {m.property_id: m for m in self.object.matches.all()}
        return ctx


class BuyUpdateView(BrokerScopedMixin, AuditMixin, GenericFormMixin, UpdateView):
    model = BuyIntent
    form_class = BuyIntentPanelForm
    page_title = "Editar intenção de compra"
    back_url_name = "panel_leads:buy_list"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["is_admin"] = self.is_admin
        return kwargs

    def get_success_url(self):
        return reverse("panel_leads:buy_detail", args=[self.object.pk])


class MatchContactedView(BrokerScopedMixin, View):
    broker_lookup = "broker"

    def post(self, request, pk, property_pk):
        intent = get_object_or_404(self.scope(BuyIntent.objects.all()), pk=pk)
        from apps.properties.models import Property

        prop = get_object_or_404(Property, pk=property_pk)
        match, _ = PropertyMatch.objects.get_or_create(intent=intent, property=prop,
                                                       defaults={"score": int(request.POST.get("score", 0) or 0)})
        match.contacted = True
        match.save(update_fields=["contacted"])
        if intent.client_id:
            from apps.crm.models import Interaction

            Interaction.objects.create(client=intent.client, broker=intent.broker, kind=Interaction.Kind.NOTE,
                                       created_by=request.user,
                                       description=f"Imóvel compatível {prop.code} apresentado ao cliente.")
        messages.success(request, f"Contato registrado para o imóvel {prop.code}.")
        return redirect("panel_leads:buy_detail", pk=pk)

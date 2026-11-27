from django.db.models import Count, Q
from django.urls import reverse
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.core.panel_views import GenericFormMixin
from apps.core.permissions import AuditMixin, BrokerScopedMixin
from apps.crm.forms import InteractionForm
from apps.crm.models import Opportunity

from .forms import ClientForm
from .models import Client


class ClientListView(BrokerScopedMixin, ListView):
    model = Client
    template_name = "panel/clients/list.html"
    context_object_name = "clients"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("broker").annotate(
            n_visits=Count("appointments", distinct=True),
            n_proposals=Count("proposals", distinct=True),
        )
        g = self.request.GET
        if g.get("q"):
            q = g["q"].strip()
            qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q)
                           | Q(whatsapp__icontains=q))
        if g.get("interest") in Client.Interest.values:
            qs = qs.filter(interest_type=g["interest"])
        if g.get("source") in Client.Source.values:
            qs = qs.filter(source=g["source"])
        if g.get("sem_corretor") == "1" and self.is_admin:
            qs = qs.filter(broker__isnull=True)
        return qs.filter(is_anonymized=False)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["interests"] = Client.Interest.choices
        ctx["sources"] = Client.Source.choices
        return ctx


class ClientDetailView(BrokerScopedMixin, DetailView):
    model = Client
    template_name = "panel/clients/detail.html"
    context_object_name = "client"

    def get_context_data(self, **kwargs):
        from apps.properties.models import PropertyView

        ctx = super().get_context_data(**kwargs)
        c = self.object
        ctx["opportunities"] = c.opportunities.select_related("property", "broker")
        ctx["interactions"] = c.interactions.select_related("created_by", "broker")[:60]
        ctx["appointments"] = c.appointments.select_related("property").order_by("-date", "-time")
        ctx["proposals"] = c.proposals.select_related("property")
        ctx["favorites"] = c.user.favorites.select_related("property") if c.user_id else []
        ctx["viewed"] = PropertyView.objects.filter(user_id=c.user_id).select_related("property")[:20] \
            if c.user_id else []
        from apps.leads.models import BuyIntent, SellRequest

        ctx["buy_intents"] = BuyIntent.objects.filter(Q(client=c) | Q(email__iexact=c.email)) if c.email else \
            BuyIntent.objects.filter(client=c)
        ctx["sell_requests"] = SellRequest.objects.filter(email__iexact=c.email) if c.email else []
        ctx["interaction_form"] = InteractionForm()
        ctx["open_opportunity"] = c.opportunities.filter(stage__in=Opportunity.OPEN_STAGES).first()
        return ctx


class ClientFormBase(BrokerScopedMixin, AuditMixin, GenericFormMixin):
    model = Client
    form_class = ClientForm
    back_url_name = "panel_clients:list"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["is_admin"] = self.is_admin
        return kwargs

    def form_valid(self, form):
        if not self.is_admin and not form.instance.broker_id:
            form.instance.broker = self.broker
        return super().form_valid(form)

    def get_success_url(self):
        return reverse("panel_clients:detail", args=[self.object.pk])


class ClientCreateView(ClientFormBase, CreateView):
    page_title = "Novo cliente"

    def form_valid(self, form):
        response = super().form_valid(form)
        from apps.crm.services import ensure_opportunity

        ensure_opportunity(self.object, broker=self.object.broker, source=self.object.source)
        return response


class ClientUpdateView(ClientFormBase, UpdateView):
    page_title = "Editar cliente"

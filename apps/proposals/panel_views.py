from django.contrib import messages
from django.db.models import Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import DetailView, ListView

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.permissions import BrokerScopedMixin

from . import services
from .forms import CounterOfferForm, DocumentForm, ProposalForm, StatusForm
from .models import Proposal, ProposalDocument


class ProposalListView(BrokerScopedMixin, ListView):
    model = Proposal
    template_name = "panel/proposals/list.html"
    context_object_name = "proposals"
    paginate_by = 25

    def get_queryset(self):
        qs = super().get_queryset().select_related("property", "client", "broker")
        g = self.request.GET
        if g.get("status") in Proposal.Status.values:
            qs = qs.filter(status=g["status"])
        elif g.get("status") == "open":
            qs = qs.filter(status__in=Proposal.OPEN_STATUSES)
        if g.get("q"):
            q = g["q"]
            qs = qs.filter(Q(code__icontains=q) | Q(property__code__icontains=q) | Q(client__name__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = self.scope(Proposal.objects.all())
        ctx["statuses"] = Proposal.Status.choices
        ctx["open_total"] = base.filter(status__in=Proposal.OPEN_STATUSES).aggregate(s=Sum("current_value"))["s"]
        ctx["open_count"] = base.filter(status__in=Proposal.OPEN_STATUSES).count()
        return ctx


class ProposalCreateView(BrokerScopedMixin, View):
    template_name = "panel/proposals/form.html"

    def get(self, request):
        initial = {k: request.GET[k] for k in ("property", "client") if request.GET.get(k)}
        form = ProposalForm(initial=initial, broker=self.broker, is_admin=self.is_admin)
        return render(request, self.template_name, {"form": form, "is_admin": self.is_admin})

    def post(self, request):
        form = ProposalForm(request.POST, request.FILES, broker=self.broker, is_admin=self.is_admin)
        if form.is_valid():
            proposal = form.save(commit=False)
            if not self.is_admin:
                proposal.broker = self.broker
            elif proposal.broker is None:
                proposal.broker = proposal.property.broker
            proposal.kind = proposal.kind or (Proposal.Kind.LOCACAO if proposal.property.is_rent
                                              else Proposal.Kind.COMPRA)
            services.create_proposal(proposal, user=request.user)
            if form.cleaned_data.get("document"):
                ProposalDocument.objects.create(proposal=proposal, file=form.cleaned_data["document"],
                                                description="Documento inicial", uploaded_by=request.user)
            log_activity(request, ActivityLog.Action.CREATE, proposal)
            messages.success(request, f"Proposta {proposal.code} registrada.")
            return redirect("panel_proposals:detail", pk=proposal.pk)
        return render(request, self.template_name, {"form": form, "is_admin": self.is_admin})


class ProposalDetailView(BrokerScopedMixin, DetailView):
    model = Proposal
    template_name = "panel/proposals/detail.html"
    context_object_name = "proposal"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["events"] = self.object.events.select_related("user")
        ctx["documents"] = self.object.documents.all()
        ctx["counter_form"] = CounterOfferForm()
        ctx["status_form"] = StatusForm(initial={"status": self.object.status})
        ctx["document_form"] = DocumentForm()
        return ctx


class ProposalActionView(BrokerScopedMixin, View):
    def post(self, request, pk, action):
        proposal = get_object_or_404(self.scope(Proposal.objects.select_related("property", "client")), pk=pk)
        if action == "counter":
            form = CounterOfferForm(request.POST)
            if form.is_valid():
                d = form.cleaned_data
                services.counter_offer(proposal, value=d["value"], side=d["side"], note=d["note"], user=request.user)
                messages.success(request, "Contraproposta registrada.")
            else:
                messages.error(request, "Informe um valor válido para a contraproposta.")
        elif action == "status":
            form = StatusForm(request.POST)
            if form.is_valid():
                services.change_status(proposal, form.cleaned_data["status"], user=request.user,
                                       note=form.cleaned_data["note"])
                messages.success(request, f"Status alterado para “{proposal.get_status_display()}”.")
        elif action == "document":
            form = DocumentForm(request.POST, request.FILES)
            if form.is_valid():
                ProposalDocument.objects.create(proposal=proposal, file=form.cleaned_data["file"],
                                                description=form.cleaned_data["description"],
                                                uploaded_by=request.user)
                messages.success(request, "Documento anexado.")
            else:
                messages.error(request, " ".join(e for errs in form.errors.values() for e in errs))
        log_activity(request, ActivityLog.Action.STATUS, proposal, f"Ação: {action}")
        return redirect(reverse("panel_proposals:detail", args=[pk]))


class DocumentDownloadView(BrokerScopedMixin, View):
    """Download protegido: documentos não ficam acessíveis por URL pública."""

    broker_lookup = "proposal__broker"

    def get(self, request, pk):
        doc = get_object_or_404(self.scope(ProposalDocument.objects.all()), pk=pk)
        try:
            return FileResponse(doc.file.open("rb"), as_attachment=True, filename=doc.filename)
        except FileNotFoundError as exc:
            raise Http404 from exc

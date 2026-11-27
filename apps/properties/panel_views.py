from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.panel_views import GenericFormMixin, GenericListMixin
from apps.core.permissions import AdminRequiredMixin, AuditDeleteMixin, AuditMixin, BrokerScopedMixin
from apps.core.utils import safe_next

from .forms import FeatureForm, OwnerForm, PropertyForm
from .models import Feature, Owner, Property, PropertyPhoto, PropertyType, Purpose


class PropertyListView(BrokerScopedMixin, ListView):
    model = Property
    template_name = "panel/properties/list.html"
    paginate_by = 20
    context_object_name = "properties"

    def get_queryset(self):
        qs = super().get_queryset().select_related("broker").prefetch_related("photos")
        g = self.request.GET
        if g.get("q"):
            q = g["q"].strip()
            qs = qs.filter(Q(code__icontains=q) | Q(title__icontains=q) | Q(neighborhood__icontains=q)
                           | Q(city__icontains=q) | Q(owner__name__icontains=q))
        if g.get("status") in Property.Status.values:
            qs = qs.filter(status=g["status"])
        if g.get("purpose") in Purpose.values:
            qs = qs.filter(purpose=g["purpose"])
        if g.get("type") in PropertyType.values:
            qs = qs.filter(property_type=g["type"])
        if g.get("broker") and self.is_admin:
            qs = qs.filter(broker_id=g["broker"])
        if g.get("featured") == "1":
            qs = qs.filter(is_featured=True)
        return qs.order_by("-updated_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        base = self.scope(Property.objects.all())
        counts = dict(base.values_list("status").annotate(n=Count("pk")).values_list("status", "n"))
        ctx["status_counts"] = [(value, label, counts.get(value, 0)) for value, label in Property.Status.choices]
        ctx["statuses"] = Property.Status.choices
        ctx["purposes"] = Purpose.choices
        ctx["types"] = PropertyType.choices
        if self.is_admin:
            from apps.brokers.models import Broker

            ctx["brokers"] = Broker.objects.active()
        return ctx


class PropertyFormMixin(BrokerScopedMixin):
    model = Property
    form_class = PropertyForm
    template_name = "panel/properties/form.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(user=self.request.user, broker=self.broker, is_admin=self.is_admin)
        return kwargs

    @transaction.atomic
    def form_valid(self, form):
        is_new = form.instance.pk is None
        obj = form.save(commit=False)
        if not self.is_admin:
            obj.broker = self.broker
        if obj.pk is None:
            obj.created_by = self.request.user
        obj.save()
        form.save_m2m()
        self.object = obj
        start = obj.photos.count()
        for i, f in enumerate(form.cleaned_data.get("new_photos") or []):
            PropertyPhoto.objects.create(property=obj, image=f, order=start + i,
                                         is_cover=(start == 0 and i == 0))
        log_activity(self.request, ActivityLog.Action.CREATE if is_new else ActivityLog.Action.UPDATE, obj,
                     f"Campos: {', '.join(form.changed_data[:12])}")
        messages.success(self.request, f"Imóvel {obj.code} salvo com sucesso.")
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        if "_continue" in self.request.POST:
            return reverse("panel_properties:edit", args=[self.object.pk])
        return reverse("panel_properties:list")


class PropertyCreateView(PropertyFormMixin, CreateView):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not self.is_admin:
            broker = self.broker
            if broker is None or not broker.can_create_properties:
                raise PermissionDenied("Seu perfil não tem permissão para cadastrar imóveis.")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        initial["status"] = Property.Status.DRAFT
        from apps.core.models import SiteSettings

        site = SiteSettings.load()
        if site.city:
            initial["city"] = site.city
        if site.state:
            initial["state"] = site.state
        return initial


class PropertyUpdateView(PropertyFormMixin, UpdateView):
    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["photos"] = self.object.photos.all()
        return ctx


class PropertyDetailView(BrokerScopedMixin, DetailView):
    model = Property
    template_name = "panel/properties/detail.html"
    context_object_name = "prop"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        from apps.leads.matching import matching_intents

        p = self.object
        ctx["appointments"] = p.appointments.select_related("broker").order_by("-date", "-time")[:10]
        ctx["proposals"] = p.proposals.select_related("client").order_by("-created_at")[:10]
        ctx["matches"] = matching_intents(p)[:10]
        ctx["status_choices"] = Property.Status.choices
        return ctx


class PropertyDeleteView(AdminRequiredMixin, AuditDeleteMixin, DeleteView):
    model = Property
    template_name = "panel/confirm_delete.html"
    success_url = reverse_lazy("panel_properties:list")


class PropertyStatusView(BrokerScopedMixin, View):
    """Mudança rápida de status (aprovar, publicar, reservar, vender...)."""

    def post(self, request, pk):
        prop = get_object_or_404(self.scope(Property.objects.all()), pk=pk)
        new_status = request.POST.get("status")
        if new_status not in Property.Status.values:
            messages.error(request, "Status inválido.")
            return redirect("panel_properties:detail", pk=pk)
        broker = self.broker
        if not self.is_admin:
            publishing = new_status in (Property.Status.PUBLISHED, Property.Status.RESERVED,
                                        Property.Status.SOLD, Property.Status.RENTED)
            if publishing and not (broker and broker.can_publish_properties):
                messages.error(request, "Envie para aprovação: somente o administrador pode publicar este imóvel.")
                return redirect("panel_properties:detail", pk=pk)
        old = prop.get_status_display()
        prop.status = new_status
        prop.save()
        log_activity(request, ActivityLog.Action.STATUS, prop, f"{old} → {prop.get_status_display()}")
        messages.success(request, f"Status alterado para “{prop.get_status_display()}”.")
        return redirect(safe_next(request, reverse("panel_properties:detail", args=[pk])))


class PropertyFeatureToggleView(AdminRequiredMixin, View):
    def post(self, request, pk):
        prop = get_object_or_404(Property, pk=pk)
        prop.is_featured = not prop.is_featured
        prop.save(update_fields=["is_featured", "updated_at"])
        log_activity(request, ActivityLog.Action.UPDATE, prop, f"Destaque: {'sim' if prop.is_featured else 'não'}")
        return redirect(safe_next(request, reverse("panel_properties:list")))


class PhotoActionView(BrokerScopedMixin, View):
    broker_lookup = "property__broker"

    def post(self, request, pk, action):
        photo = get_object_or_404(self.scope(PropertyPhoto.objects.select_related("property")), pk=pk)
        prop = photo.property
        if action == "delete":
            photo.delete()
            if not prop.photos.filter(is_cover=True).exists():
                first = prop.photos.first()
                if first:
                    first.is_cover = True
                    first.save(update_fields=["is_cover"])
            messages.success(request, "Foto removida.")
        elif action == "cover":
            photo.is_cover = True
            photo.save()
            messages.success(request, "Foto definida como capa.")
        elif action in ("up", "down"):
            photos = list(prop.photos.order_by("order", "pk"))
            idx = photos.index(photo)
            swap = idx - 1 if action == "up" else idx + 1
            if 0 <= swap < len(photos):
                photos[idx], photos[swap] = photos[swap], photos[idx]
                for order, ph in enumerate(photos):
                    PropertyPhoto.objects.filter(pk=ph.pk).update(order=order)
        elif action == "caption":
            photo.caption = request.POST.get("caption", "")[:140]
            photo.save(update_fields=["caption"])
        return redirect(reverse("panel_properties:edit", args=[prop.pk]) + "#fotos")


# ----------------------------------------------------------------- proprietários
class OwnerListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = Owner
    page_title = "Proprietários"
    columns = [("Nome", "name"), ("Documento", "document"), ("Telefone", "phone"), ("E-mail", "email")]
    create_url_name = "panel_properties:owner_create"
    edit_url_name = "panel_properties:owner_edit"
    delete_url_name = "panel_properties:owner_delete"
    search_fields = ["name", "document", "email", "phone"]


class OwnerFormBase(AdminRequiredMixin, AuditMixin, GenericFormMixin):
    model = Owner
    form_class = OwnerForm
    success_url = reverse_lazy("panel_properties:owners")
    back_url_name = "panel_properties:owners"


class OwnerCreateView(OwnerFormBase, CreateView):
    pass


class OwnerUpdateView(OwnerFormBase, UpdateView):
    pass


class OwnerDeleteView(AdminRequiredMixin, AuditDeleteMixin, DeleteView):
    model = Owner
    template_name = "panel/confirm_delete.html"
    success_url = reverse_lazy("panel_properties:owners")


# ----------------------------------------------------------------- características
class FeatureListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = Feature
    page_title = "Características dos imóveis"
    columns = [("Nome", "name"), ("Ícone", "icon")]
    create_url_name = "panel_properties:feature_create"
    edit_url_name = "panel_properties:feature_edit"
    delete_url_name = "panel_properties:feature_delete"
    search_fields = ["name"]


class FeatureFormBase(AdminRequiredMixin, AuditMixin, GenericFormMixin):
    model = Feature
    form_class = FeatureForm
    success_url = reverse_lazy("panel_properties:features")
    back_url_name = "panel_properties:features"


class FeatureCreateView(FeatureFormBase, CreateView):
    pass


class FeatureUpdateView(FeatureFormBase, UpdateView):
    pass


class FeatureDeleteView(AdminRequiredMixin, AuditDeleteMixin, DeleteView):
    model = Feature
    template_name = "panel/confirm_delete.html"
    success_url = reverse_lazy("panel_properties:features")

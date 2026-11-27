from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import DeleteView, ListView, UpdateView
from django.views.generic.edit import CreateView

from .forms import SiteSettingsForm, TestimonialForm
from .models import ActivityLog, SiteSettings, Testimonial
from .permissions import AdminRequiredMixin, AuditDeleteMixin, AuditMixin


class GenericListMixin:
    """Contexto para o template genérico de listagem do painel."""

    columns: list[tuple[str, str]] = []
    page_title = ""
    create_url_name = ""
    edit_url_name = ""
    delete_url_name = ""
    detail_url_name = ""
    search_fields: list[str] = []
    paginate_by = 25
    template_name = "panel/generic_list.html"

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.GET.get("q", "").strip()
        if q and self.search_fields:
            cond = Q()
            for f in self.search_fields:
                cond |= Q(**{f"{f}__icontains": q})
            qs = qs.filter(cond)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            columns=self.columns,
            page_title=self.page_title,
            create_url_name=self.create_url_name,
            edit_url_name=self.edit_url_name,
            delete_url_name=self.delete_url_name,
            detail_url_name=self.detail_url_name,
            searchable=bool(self.search_fields),
            q=self.request.GET.get("q", ""),
        )
        return ctx


class GenericFormMixin:
    template_name = "panel/generic_form.html"
    page_title = ""
    back_url_name = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["page_title"] = self.page_title or (
            f"Editar {self.model._meta.verbose_name}" if getattr(self, "object", None) and self.object.pk
            else f"Novo(a) {self.model._meta.verbose_name}"
        )
        ctx["back_url_name"] = self.back_url_name
        return ctx


class SiteSettingsView(AdminRequiredMixin, AuditMixin, GenericFormMixin, UpdateView):
    model = SiteSettings
    form_class = SiteSettingsForm
    page_title = "Informações do site"
    template_name = "panel/core/site_settings.html"
    success_url = reverse_lazy("panel_core:settings")

    def get_object(self, queryset=None):
        obj, _ = SiteSettings.objects.get_or_create(pk=1)
        return obj


class TestimonialListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = Testimonial
    page_title = "Depoimentos de clientes"
    columns = [("Nome", "name"), ("Contexto", "city"), ("Nota", "rating"), ("Autorizado", "consent_to_publish"),
               ("Ativo", "is_active")]
    create_url_name = "panel_core:testimonial_create"
    edit_url_name = "panel_core:testimonial_edit"
    delete_url_name = "panel_core:testimonial_delete"
    search_fields = ["name", "text"]


class TestimonialFormBase(AdminRequiredMixin, AuditMixin, GenericFormMixin):
    model = Testimonial
    form_class = TestimonialForm
    success_url = reverse_lazy("panel_core:testimonials")
    back_url_name = "panel_core:testimonials"


class TestimonialCreateView(TestimonialFormBase, CreateView):
    pass


class TestimonialUpdateView(TestimonialFormBase, UpdateView):
    pass


class TestimonialDeleteView(AdminRequiredMixin, AuditDeleteMixin, DeleteView):
    model = Testimonial
    template_name = "panel/confirm_delete.html"
    success_url = reverse_lazy("panel_core:testimonials")


class ActivityLogListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = ActivityLog
    page_title = "Registro de atividades administrativas"
    columns = [("Data", "created_at"), ("Usuário", "user"), ("Ação", "action"), ("Entidade", "model_label"),
               ("Objeto", "object_repr"), ("Descrição", "description"), ("IP", "ip_address")]
    search_fields = ["object_repr", "description", "user__email", "model_label"]
    paginate_by = 50

    def get_queryset(self):
        return super().get_queryset().select_related("user")

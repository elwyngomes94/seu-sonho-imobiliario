from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, ListView, UpdateView

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.panel_views import GenericFormMixin, GenericListMixin
from apps.core.permissions import AdminRequiredMixin, AuditMixin, is_admin

from .forms import DeletionProcessForm, PanelUserForm
from .models import DataDeletionRequest, User
from .services import anonymize_person


class UserListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = User
    page_title = "Usuários do sistema"
    columns = [("Nome", "get_full_name"), ("E-mail", "email"), ("Perfil", "role"), ("Ativo", "is_active"),
               ("Último acesso", "last_login")]
    create_url_name = "panel_accounts:user_create"
    edit_url_name = "panel_accounts:user_edit"
    search_fields = ["first_name", "last_name", "email"]

    def get_queryset(self):
        qs = super().get_queryset()
        role = self.request.GET.get("role")
        return qs.filter(role=role) if role in User.Role.values else qs


class UserFormBase(AdminRequiredMixin, AuditMixin, GenericFormMixin):
    model = User
    form_class = PanelUserForm
    success_url = reverse_lazy("panel_accounts:users")
    back_url_name = "panel_accounts:users"


class UserCreateView(UserFormBase, CreateView):
    page_title = "Novo usuário"


class UserUpdateView(UserFormBase, UpdateView):
    page_title = "Editar usuário"


class DeletionRequestListView(AdminRequiredMixin, GenericListMixin, ListView):
    model = DataDeletionRequest
    page_title = "LGPD — solicitações de exclusão de dados"
    columns = [("Recebida", "created_at"), ("Titular", "name"), ("E-mail", "email"), ("Status", "status"),
               ("Concluída", "resolved_at")]
    detail_url_name = "panel_accounts:deletion_detail"
    search_fields = ["name", "email"]


def deletion_detail(request, pk):
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not is_admin(request.user):
        raise PermissionDenied
    obj = get_object_or_404(DataDeletionRequest, pk=pk)
    form = DeletionProcessForm(request.POST or None, instance=obj)
    summary = None
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if form.cleaned_data.get("anonymize_now"):
            summary = anonymize_person(obj.email, obj.user)
            obj.status = (DataDeletionRequest.Status.PARTIAL if summary.get("retencao_legal")
                          else DataDeletionRequest.Status.DONE)
            log_activity(request, ActivityLog.Action.PRIVACY, obj, f"Anonimização executada: {summary}")
        if obj.status in (DataDeletionRequest.Status.DONE, DataDeletionRequest.Status.PARTIAL,
                          DataDeletionRequest.Status.REJECTED) and not obj.resolved_at:
            obj.resolved_at = timezone.now()
            obj.resolved_by = request.user
        obj.save()
        messages.success(request, "Solicitação atualizada.")
        if summary is None:
            return redirect("panel_accounts:deletion_detail", pk=obj.pk)
    return render(request, "panel/accounts/deletion_detail.html",
                  {"obj": obj, "form": form, "summary": summary, "is_admin": True})

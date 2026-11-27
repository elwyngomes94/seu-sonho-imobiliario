"""Controle de acesso do painel: administradores veem tudo, corretores veem o que é seu."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .audit import log_activity
from .models import ActivityLog


def is_admin(user) -> bool:
    return bool(user and user.is_authenticated and user.is_active and
                (user.is_superuser or getattr(user, "role", None) == "admin"))


def get_broker(user):
    """Retorna o perfil de corretor ativo do usuário (ou None)."""
    if not (user and user.is_authenticated and getattr(user, "role", None) == "broker"):
        return None
    broker = getattr(user, "broker_profile", None)
    return broker if broker is not None and broker.is_active else None


def is_staff_member(user) -> bool:
    return is_admin(user) or get_broker(user) is not None


class PanelAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Acesso ao painel: administradores e corretores ativos."""

    def test_func(self) -> bool:
        return is_staff_member(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            if getattr(self.request.user, "role", None) == "client":
                messages.info(self.request, "Esta área é exclusiva da equipe. Você foi levado à sua conta.")
                return redirect("clients:dashboard")
            raise PermissionDenied("Acesso não autorizado.")
        return super().handle_no_permission()

    @property
    def broker(self):
        return get_broker(self.request.user)

    @property
    def is_admin(self) -> bool:
        return is_admin(self.request.user)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["is_admin"] = self.is_admin
        ctx["current_broker"] = self.broker
        return ctx


class AdminRequiredMixin(PanelAccessMixin):
    def test_func(self) -> bool:
        return is_admin(self.request.user)


class BrokerScopedMixin(PanelAccessMixin):
    """Restringe o queryset ao corretor logado (administrador vê tudo).

    `broker_lookup` aceita caminhos como "broker" ou "property__broker".
    """

    broker_lookup = "broker"

    def scope(self, qs):
        if self.is_admin:
            return qs
        broker = self.broker
        if broker is None:
            return qs.none()
        return qs.filter(**{self.broker_lookup: broker})

    def get_queryset(self):
        return self.scope(super().get_queryset())


class AuditMixin:
    """Registra criação/alteração em formulários do painel."""

    audit_action = None

    def form_valid(self, form):
        is_new = form.instance.pk is None
        response = super().form_valid(form)
        action = self.audit_action or (ActivityLog.Action.CREATE if is_new else ActivityLog.Action.UPDATE)
        changed = ", ".join(form.changed_data[:12]) if hasattr(form, "changed_data") else ""
        log_activity(self.request, action, self.object, f"Campos: {changed}" if changed else "")
        messages.success(self.request, "Registro salvo com sucesso.")
        return response


class AuditDeleteMixin:
    def form_valid(self, form):
        obj = self.get_object()
        log_activity(self.request, ActivityLog.Action.DELETE, obj)
        messages.success(self.request, "Registro excluído.")
        return super().form_valid(form)

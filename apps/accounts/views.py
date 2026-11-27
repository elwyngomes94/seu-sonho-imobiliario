from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods

from apps.core.audit import log_activity
from apps.core.models import ActivityLog, SiteSettings
from apps.core.permissions import is_staff_member

from .forms import (
    LoginForm,
    SignupForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)


class SiteContextMixin:
    """As views de autenticação do Django colocam um objeto `site` (django.contrib.sites) no contexto,
    que sobrescreve as informações do site da imobiliária. Restaura as configurações certas."""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["site"] = SiteSettings.load()
        return ctx


class LoginView(SiteContextMixin, auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if is_staff_member(self.request.user):
            log_activity(self.request, ActivityLog.Action.LOGIN, self.request.user)
        return response


class LogoutView(SiteContextMixin, auth_views.LogoutView):
    next_page = reverse_lazy("website:home")


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("accounts:redirect")
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        from apps.clients.services import link_client_to_user

        link_client_to_user(user)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(request, "Conta criada! Agora você pode favoritar imóveis e acompanhar suas visitas.")
        next_url = request.GET.get("next")
        from django.utils.http import url_has_allowed_host_and_scheme

        if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}, request.is_secure()):
            return redirect(next_url)
        return redirect("clients:dashboard")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def redirect_after_login(request):
    """Direciona cada perfil para sua área."""
    if is_staff_member(request.user):
        return redirect("panel_reports:dashboard")
    return redirect("clients:dashboard")


class PasswordChangeView(SiteContextMixin, auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("accounts:redirect")

    def form_valid(self, form):
        messages.success(self.request, "Senha alterada com sucesso.")
        return super().form_valid(form)


class PasswordResetView(SiteContextMixin, auth_views.PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/emails/password_reset.txt"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    form_class = StyledPasswordResetForm
    success_url = reverse_lazy("accounts:password_reset_done")


class PasswordResetDoneView(SiteContextMixin, auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(SiteContextMixin, auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = StyledSetPasswordForm
    success_url = reverse_lazy("accounts:password_reset_complete")


class PasswordResetCompleteView(SiteContextMixin, auth_views.PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"

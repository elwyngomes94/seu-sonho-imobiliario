"""Área do cliente: favoritos, visitas, solicitações, dados pessoais e privacidade."""
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.forms import DataDeletionRequestForm, ProfileForm
from apps.accounts.services import export_personal_data
from apps.appointments.models import Appointment
from apps.leads.models import BuyIntent, SellRequest
from apps.properties.models import Property, PropertyView
from apps.proposals.models import Proposal

from .models import Client, Favorite


def _client(user):
    return Client.objects.filter(user=user).first()


def _appointments(user):
    client = _client(user)
    cond = Q(email__iexact=user.email)
    if client:
        cond |= Q(client=client)
    return Appointment.objects.filter(cond).select_related("property", "broker").order_by("-date", "-time")


def _recent_views(user, limit):
    ids = []
    for pid in PropertyView.objects.filter(user=user).values_list("property_id", flat=True)[:100]:
        if pid not in ids:
            ids.append(pid)
        if len(ids) >= limit:
            break
    props = {p.pk: p for p in Property.objects.public().filter(pk__in=ids).prefetch_related("photos")}
    return [props[i] for i in ids if i in props]


@login_required
def dashboard(request):
    if getattr(request.user, "role", "client") != "client":
        return redirect("panel_reports:dashboard")
    client = _client(request.user)
    ctx = {
        "client": client,
        "favorites": Favorite.objects.filter(user=request.user).select_related("property")[:6],
        "appointments": _appointments(request.user).filter(date__gte=timezone.localdate())[:5],
        "sell_requests": SellRequest.objects.filter(email__iexact=request.user.email)[:5],
        "buy_intents": BuyIntent.objects.filter(email__iexact=request.user.email)[:5],
        "recent_views": _recent_views(request.user, 4),
        "proposals": Proposal.objects.filter(client=client).select_related("property")[:5] if client else [],
        "favorite_ids": set(Favorite.objects.filter(user=request.user).values_list("property_id", flat=True)),
    }
    return render(request, "clients/dashboard.html", ctx)


@login_required
def favorites(request):
    favs = Favorite.objects.filter(user=request.user).select_related("property", "property__broker") \
        .prefetch_related("property__photos")
    return render(request, "clients/favorites.html", {
        "favorites": favs, "favorite_ids": set(favs.values_list("property_id", flat=True))})


@require_POST
def toggle_favorite(request, code):
    """Adiciona/remove favorito. Responde JSON para AJAX e redireciona sem JS."""
    is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest"
    if not request.user.is_authenticated:
        if is_ajax:
            return JsonResponse({"ok": False, "login_required": True}, status=401)
        messages.info(request, "Entre ou crie sua conta para salvar favoritos.")
        return redirect(f"{reverse('accounts:login')}?next={reverse('website:property_short', args=[code])}")
    prop = get_object_or_404(Property.objects.public(), code=code)
    fav, created = Favorite.objects.get_or_create(user=request.user, property=prop)
    if not created:
        fav.delete()
    if is_ajax:
        return JsonResponse({"ok": True, "favorited": created,
                             "count": Favorite.objects.filter(user=request.user).count()})
    messages.success(request, "Imóvel salvo nos favoritos." if created else "Imóvel removido dos favoritos.")
    return redirect(prop.get_absolute_url())


@login_required
def appointments(request):
    return render(request, "clients/appointments.html", {"appointments": _appointments(request.user)})


@login_required
@require_POST
def cancel_appointment(request, pk):
    from apps.appointments.services import change_status

    appt = get_object_or_404(_appointments(request.user), pk=pk)
    if appt.status in Appointment.ACTIVE_STATUSES:
        change_status(appt, Appointment.Status.CANCELED, user=request.user, note="Cancelado pelo cliente no site.")
        messages.success(request, "Visita cancelada. O corretor foi avisado.")
    return redirect("clients:appointments")


@login_required
def requests_view(request):
    client = _client(request.user)
    return render(request, "clients/requests.html", {
        "sell_requests": SellRequest.objects.filter(email__iexact=request.user.email).prefetch_related("photos"),
        "buy_intents": BuyIntent.objects.filter(email__iexact=request.user.email),
        "proposals": Proposal.objects.filter(client=client).select_related("property") if client else [],
    })


@login_required
def history(request):
    views = PropertyView.objects.filter(user=request.user).select_related("property")[:50]
    return render(request, "clients/history.html", {"views": views})


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        client = _client(user)
        if client:
            client.name = user.get_full_name() or client.name
            client.phone = user.phone or client.phone
            client.whatsapp = user.whatsapp or client.whatsapp
            client.save()
        messages.success(request, "Dados atualizados.")
        return redirect("clients:profile")
    return render(request, "clients/profile.html", {"form": form})


@login_required
def privacy(request):
    initial = {"name": request.user.get_full_name(), "email": request.user.email}
    form = DataDeletionRequestForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        req = form.save(commit=False)
        req.user = request.user
        req.email = request.user.email
        req.save()
        from apps.notifications.services import notify_admins

        notify_admins("Solicitação LGPD de exclusão de dados", f"{req.name} solicitou exclusão dos dados.",
                      url=f"/painel/usuarios/lgpd/{req.pk}/", category="privacy")
        messages.success(request, "Solicitação registrada. Responderemos pelo seu e-mail em até 15 dias.")
        return redirect("clients:privacy")
    return render(request, "clients/privacy.html", {
        "form": form, "requests": request.user.deletion_requests.all(),
    })


@login_required
def export_data(request):
    data = export_personal_data(request.user)
    response = HttpResponse(json.dumps(data, cls=DjangoJSONEncoder, ensure_ascii=False, indent=2),
                            content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="meus-dados-seu-sonho.json"'
    return response

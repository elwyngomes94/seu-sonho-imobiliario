"""Site público da SEU SONHO IMOBILIÁRIO."""
from __future__ import annotations

import io

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.cache import cache_page
from django.views.decorators.http import require_GET, require_POST

from apps.appointments.forms import VisitRequestForm
from apps.appointments.services import available_slots, create_appointment
from apps.brokers.models import Broker
from apps.clients.models import Favorite
from apps.core.models import Testimonial
from apps.leads.forms import BuyIntentForm, ContactForm, PropertyInfoForm, SellRequestForm
from apps.leads.matching import matching_properties
from apps.leads.models import BuyIntent, SellRequest
from apps.leads.services import create_buy_intent, create_sell_request, register_contact
from apps.properties.filters import ORDERING_CHOICES, PropertyFilter
from apps.properties.models import Feature, Property, PropertyType, PropertyView, Purpose

from .seo import organization_ld, property_ld


def _public():
    return Property.objects.public().select_related("broker").prefetch_related("photos")


def _favorite_ids(request) -> set[int]:
    if request.user.is_authenticated:
        return set(Favorite.objects.filter(user=request.user).values_list("property_id", flat=True))
    return set()


def _cities():
    return (Property.objects.public().values_list("city", flat=True).order_by("city").distinct())


# --------------------------------------------------------------------------- páginas
def home(request):
    public = _public()
    type_counts = dict(Property.objects.public().values_list("property_type").annotate(n=Count("pk"))
                       .values_list("property_type", "n"))
    ctx = {
        "featured": public.filter(is_featured=True, status=Property.Status.PUBLISHED)[:6],
        "recent": public.order_by("-published_at")[:8],
        "for_sale": public.filter(purpose=Purpose.VENDA, status=Property.Status.PUBLISHED)[:4],
        "for_rent": public.filter(purpose=Purpose.ALUGUEL, status=Property.Status.PUBLISHED)[:4],
        "categories": [
            {"key": "casa", "label": "Casas", "icon": "house-door",
             "n": type_counts.get("casa", 0) + type_counts.get("sobrado", 0) + type_counts.get("casa_condominio", 0),
             "qs": "tipo=casa&tipo=sobrado&tipo=casa_condominio"},
            {"key": "apartamento", "label": "Apartamentos", "icon": "building",
             "n": type_counts.get("apartamento", 0) + type_counts.get("cobertura", 0),
             "qs": "tipo=apartamento&tipo=cobertura"},
            {"key": "terreno", "label": "Terrenos", "icon": "bounding-box",
             "n": type_counts.get("terreno", 0) + type_counts.get("rural", 0), "qs": "tipo=terreno&tipo=rural"},
            {"key": "comercial", "label": "Comerciais", "icon": "shop",
             "n": type_counts.get("comercial", 0) + type_counts.get("sala", 0) + type_counts.get("galpao", 0),
             "qs": "tipo=comercial&tipo=sala&tipo=galpao"},
        ],
        "brokers": Broker.objects.active().filter(show_on_website=True)[:4],
        "testimonials": Testimonial.objects.filter(is_active=True, consent_to_publish=True)[:6],
        "cities": _cities(),
        "types": PropertyType.choices,
        "favorite_ids": _favorite_ids(request),
        "stats": {"properties": Property.objects.public().count(),
                  "brokers": Broker.objects.active().count(),
                  "cities": _cities().count()},
        "organization_ld": organization_ld(request),
    }
    return render(request, "website/home.html", ctx)


def search(request):
    f = PropertyFilter(request.GET, queryset=_public())
    paginator = Paginator(f.qs, 12)
    page = paginator.get_page(request.GET.get("page"))
    neighborhoods = []
    if request.GET.get("cidade"):
        neighborhoods = (Property.objects.public().filter(city__iexact=request.GET["cidade"])
                         .values_list("neighborhood", flat=True).order_by("neighborhood").distinct())
    ctx = {
        "filter": f, "page_obj": page, "properties": page.object_list, "total": paginator.count,
        "cities": _cities(), "neighborhoods": neighborhoods, "types": PropertyType.choices,
        "purposes": Purpose.choices, "orderings": ORDERING_CHOICES, "features": Feature.objects.all(),
        "selected_types": request.GET.getlist("tipo"),
        "selected_features": request.GET.getlist("caracteristicas"),
        "favorite_ids": _favorite_ids(request),
    }
    ctx.update(_search_menu(request))
    template = "website/partials/results.html" if request.headers.get("x-requested-with") == "XMLHttpRequest" \
        else "website/search.html"
    return render(request, template, ctx)


TYPE_GROUPS = [
    ("Residencial", "house-door", ["apartamento", "casa", "casa_condominio", "sobrado", "cobertura"]),
    ("Terrenos e rurais", "tree", ["terreno", "rural"]),
    ("Comercial", "shop", ["comercial", "sala", "galpao"]),
]
TYPE_ICONS = {
    "apartamento": "building", "casa": "house", "casa_condominio": "houses", "sobrado": "house-up",
    "cobertura": "buildings", "terreno": "bounding-box", "rural": "tree", "comercial": "shop",
    "sala": "briefcase", "galpao": "box-seam",
}
TYPE_SHORT = {"casa_condominio": "Condomínio", "comercial": "Loja / prédio", "sala": "Sala", "rural": "Chácara"}
AREA_PRESETS = [("Até 70 m²", "", "70"), ("70 a 150 m²", "70", "150"), ("150 a 300 m²", "150", "300"),
                ("Acima de 300 m²", "300", "")]
PRICE_PRESETS = {
    "venda": [("Até 300 mil", "", "300000"), ("300 a 600 mil", "300000", "600000"),
              ("600 mil a 1 mi", "600000", "1000000"), ("Acima de 1 mi", "1000000", "")],
    "aluguel": [("Até R$ 2 mil", "", "2000"), ("R$ 2 a 4 mil", "2000", "4000"),
                ("R$ 4 a 8 mil", "4000", "8000"), ("Acima de R$ 8 mil", "8000", "")],
}


def _search_menu(request) -> dict:
    """Monta o menu de busca: grupos de tipo, faixas de preço e filtros ativos removíveis."""
    from apps.core.templatetags.ssi import brl

    g = request.GET
    labels = dict(PropertyType.choices)
    feature_names = dict(Feature.objects.values_list("slug", "name"))

    def without(key, value=None):
        q = g.copy()
        q.pop("page", None)
        if value is None:
            q.pop(key, None)
        else:
            q.setlist(key, [v for v in q.getlist(key) if v != value])
        encoded = q.urlencode()
        return f"?{encoded}" if encoded else "?"

    active = []
    if g.get("q"):
        active.append((f"“{g['q']}”", without("q")))
    if g.get("finalidade") in Purpose.values:
        active.append((dict(Purpose.choices)[g["finalidade"]], without("finalidade")))
    for t in g.getlist("tipo"):
        if t in labels:
            active.append((labels[t], without("tipo", t)))
    if g.get("cidade"):
        active.append((g["cidade"], without("cidade")))
    if g.get("bairro"):
        active.append((g["bairro"], without("bairro")))
    lo, hi = g.get("preco_min"), g.get("preco_max")
    if lo or hi:
        text = f"{brl(lo)} a {brl(hi)}" if lo and hi else (f"A partir de {brl(lo)}" if lo else f"Até {brl(hi)}")
        q = g.copy()
        q.pop("preco_min", None), q.pop("preco_max", None), q.pop("page", None)
        active.append((text, f"?{q.urlencode()}"))
    for key, singular in (("quartos", "quarto"), ("banheiros", "banheiro"), ("vagas", "vaga")):
        if g.get(key):
            active.append((f"{g[key]}+ {singular}s", without(key)))
    if g.get("area_min") or g.get("area_max"):
        q = g.copy()
        q.pop("area_min", None), q.pop("area_max", None), q.pop("page", None)
        active.append((f"Área {g.get('area_min') or '0'}–{g.get('area_max') or '∞'} m²", f"?{q.urlencode()}"))
    for key, label in (("piscina", "Piscina"), ("mobiliado", "Mobiliado"), ("suite", "Com suíte")):
        if g.get(key):
            active.append((label, without(key)))
    for slug in g.getlist("caracteristicas"):
        if slug in feature_names:
            active.append((feature_names[slug], without("caracteristicas", slug)))

    selected_types = set(g.getlist("tipo"))
    type_groups = [{"label": label, "icon": icon,
                    "types": [(t, TYPE_SHORT.get(t, labels[t]), TYPE_ICONS.get(t, "house")) for t in keys if t in labels]}
                   for label, icon, keys in TYPE_GROUPS]
    counts = {
        "tipo": len(selected_types),
        "local": int(bool(g.get("cidade"))) + int(bool(g.get("bairro"))),
        "preco": int(bool(lo or hi)),
        "comodos": sum(1 for k in ("quartos", "banheiros", "vagas") if g.get(k)),
        "area": int(bool(g.get("area_min") or g.get("area_max"))),
        "extras": sum(1 for k in ("piscina", "mobiliado", "suite") if g.get(k)) + len(g.getlist("caracteristicas")),
    }
    return {
        "active_filters": active,
        "active_count": len(active),
        "type_groups": type_groups,
        "price_presets": PRICE_PRESETS.get(g.get("finalidade") or "venda"),
        "group_counts": counts,
        "room_options": ["1", "2", "3", "4"],
        "area_presets": AREA_PRESETS,
    }


def _record_view(request, prop: Property) -> None:
    """Conta uma visualização por sessão/dia (base do relatório 'mais visualizados')."""
    if not request.session.session_key:
        request.session.save()
    key = f"viewed:{prop.pk}:{timezone.localdate().isoformat()}"
    if request.session.get(key):
        return
    request.session[key] = True
    Property.objects.filter(pk=prop.pk).update(views_count=F("views_count") + 1)
    PropertyView.objects.create(property=prop, session_key=request.session.session_key or "",
                                user=request.user if request.user.is_authenticated else None)


def property_detail(request, slug):
    prop = Property.objects.filter(slug=slug).select_related("broker").prefetch_related("photos", "features").first()
    if prop is None:
        raise Http404("Imóvel não encontrado")
    if not prop.is_public:
        from apps.core.permissions import is_staff_member

        if not is_staff_member(request.user):  # equipe pode pré-visualizar
            return render(request, "website/property_unavailable.html", {"prop": prop}, status=410)
    info_form = PropertyInfoForm(request.POST or None, property=prop)
    if request.method == "POST" and info_form.is_valid():
        d = info_form.cleaned_data
        register_contact(name=d["name"], email=d["email"], phone=d["phone"], message=d["message"], property=prop,
                         user=request.user)
        messages.success(request, "Recebemos sua mensagem! O corretor responsável entrará em contato em breve.")
        return redirect(prop.get_absolute_url() + "#contato")
    if request.method == "GET":
        _record_view(request, prop)
    photos = list(prop.photos.all())
    ctx = {
        "prop": prop, "photos": photos, "features": prop.features.all(), "similar": prop.similar(4),
        "info_form": info_form, "visit_form": VisitRequestForm(),
        "is_favorite": prop.pk in _favorite_ids(request),
        "in_compare": prop.pk in request.session.get("compare", []),
        "ld": property_ld(request, prop, photos),
        "share_text": f"{prop.title} — {prop.code}",
    }
    return render(request, "website/property_detail.html", ctx)


def property_short(request, code):
    """Link personalizado curto: /i/SSI00001/ → página do imóvel."""
    prop = get_object_or_404(Property, code=code.upper())
    return redirect(prop.get_absolute_url(), permanent=False)


@cache_page(60 * 60 * 24)
def property_qr(request, code):
    """QR Code individual do imóvel (PNG) para placas, panfletos e vitrines."""
    import qrcode
    from qrcode.constants import ERROR_CORRECT_M

    prop = get_object_or_404(Property, code=code.upper())
    qr = qrcode.QRCode(version=None, error_correction=ERROR_CORRECT_M, box_size=12, border=2)
    qr.add_data(prop.absolute_short_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0B1F3A", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer)  # PilImage salva em PNG por padrão
    response = HttpResponse(buffer.getvalue(), content_type="image/png")
    if request.GET.get("download"):
        response["Content-Disposition"] = f'attachment; filename="qrcode-{prop.code}.png"'
    return response


def schedule_visit(request, code):
    prop = get_object_or_404(Property.objects.public().select_related("broker"), code=code.upper())
    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.get_full_name(), "email": request.user.email,
                   "phone": request.user.whatsapp or request.user.phone}
    form = VisitRequestForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            appt = create_appointment(property=prop, name=d["name"], phone=d["phone"], email=d["email"],
                                      date=d["date"], time=d["time"], notes=d["notes"], user=request.user)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            request.session["last_appointment"] = appt.pk
            return redirect("website:visit_success", code=prop.code)
    return render(request, "website/schedule_visit.html", {"prop": prop, "form": form})


def visit_success(request, code):
    prop = get_object_or_404(Property, code=code.upper())
    from apps.appointments.models import Appointment

    appt = Appointment.objects.filter(pk=request.session.get("last_appointment"), property=prop).first()
    return render(request, "website/visit_success.html", {"prop": prop, "appt": appt})


@require_GET
def visit_slots(request, code):
    prop = get_object_or_404(Property.objects.public().select_related("broker"), code=code.upper())
    date = parse_date(request.GET.get("date", "") or "")
    if not date:
        return JsonResponse({"slots": [], "message": "Data inválida."}, status=400)
    slots = available_slots(prop.broker, date)
    msg = "" if slots else "Sem horários disponíveis nesta data. Experimente outro dia."
    return JsonResponse({"slots": slots, "message": msg})


# --------------------------------------------------------------------------- corretores
def brokers(request):
    team = Broker.objects.active().filter(show_on_website=True).annotate(
        n_props=Count("properties", filter=Q(properties__status__in=Property.PUBLIC_STATUSES)))
    return render(request, "website/brokers.html", {"brokers": team})


def broker_detail(request, slug):
    broker = get_object_or_404(Broker.objects.active().filter(show_on_website=True), slug=slug)
    props = _public().filter(broker=broker)
    page = Paginator(props, 9).get_page(request.GET.get("page"))
    return render(request, "website/broker_detail.html", {
        "broker": broker, "page_obj": page, "properties": page.object_list, "favorite_ids": _favorite_ids(request),
    })


# --------------------------------------------------------------------------- institucional
def about(request):
    return render(request, "website/about.html", {
        "brokers": Broker.objects.active().filter(show_on_website=True)[:8],
        "testimonials": Testimonial.objects.filter(is_active=True, consent_to_publish=True)[:6],
        "stats": {"properties": Property.objects.public().count(), "brokers": Broker.objects.active().count()},
    })


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        from apps.leads.models import ContactRequest

        register_contact(name=d["name"], email=d["email"], phone=d["phone"], message=d["message"],
                         kind=ContactRequest.Kind.CONTACT, user=request.user)
        messages.success(request, "Mensagem enviada! Retornaremos em breve.")
        return redirect("website:contact")
    return render(request, "website/contact.html", {"form": form})


def sell(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.get_full_name(), "email": request.user.email, "phone": request.user.phone,
                   "whatsapp": request.user.whatsapp}
    form = SellRequestForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        req = create_sell_request(form.model_data(), form.cleaned_data.get("photos") or [], request.user)
        request.session["last_sell_request"] = req.pk
        return redirect("website:sell_success", protocol=req.protocol)
    return render(request, "website/sell.html", {"form": form})


def sell_success(request, protocol):
    req = get_object_or_404(SellRequest, protocol=protocol, pk=request.session.get("last_sell_request") or 0)
    return render(request, "website/sell_success.html", {"req": req})


def buy(request):
    initial = {}
    if request.user.is_authenticated:
        initial = {"name": request.user.get_full_name(), "email": request.user.email, "phone": request.user.phone,
                   "whatsapp": request.user.whatsapp}
    if request.GET.get("cidade"):
        initial["city"] = request.GET["cidade"]
    form = BuyIntentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        intent = create_buy_intent(form.model_data(), form.cleaned_data.get("features"), request.user)
        request.session["last_buy_intent"] = intent.pk
        return redirect("website:buy_success", protocol=intent.protocol)
    return render(request, "website/buy.html", {"form": form, "cities": _cities()})


def buy_success(request, protocol):
    intent = get_object_or_404(BuyIntent, protocol=protocol, pk=request.session.get("last_buy_intent") or 0)
    matches = matching_properties(intent, limit=9)
    return render(request, "website/buy_success.html", {"intent": intent, "matches": matches,
                                                        "favorite_ids": _favorite_ids(request)})


def privacy(request):
    return render(request, "website/privacy.html")


def terms(request):
    return render(request, "website/terms.html")


def data_request(request):
    """Canal público para o titular solicitar exclusão de dados (sem conta)."""
    from apps.accounts.forms import DataDeletionRequestForm

    form = DataDeletionRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        req = form.save()
        from apps.notifications.services import notify_admins

        notify_admins("Solicitação LGPD de exclusão de dados", f"{req.name} <{req.email}>",
                      url=f"/painel/usuarios/lgpd/{req.pk}/", category="privacy")
        messages.success(request, "Solicitação registrada. Confirmaremos sua identidade pelo e-mail informado.")
        return redirect("website:privacy")
    return render(request, "website/data_request.html", {"form": form})


# --------------------------------------------------------------------------- comparador
def compare(request):
    ids = request.session.get("compare", [])
    props = {p.pk: p for p in _public().prefetch_related("features").filter(pk__in=ids)}
    items = [props[i] for i in ids if i in props]
    all_features = sorted({f for p in items for f in p.features.all()}, key=lambda f: f.name)
    return render(request, "website/compare.html", {"items": items, "all_features": all_features,
                                                    "max_items": settings.COMPARE_MAX_ITEMS})


@require_POST
def compare_toggle(request, code):
    prop = get_object_or_404(Property.objects.public(), code=code.upper())
    ids: list[int] = list(request.session.get("compare", []))
    added = False
    message = ""
    if prop.pk in ids:
        ids.remove(prop.pk)
        message = "Removido do comparador."
    elif len(ids) >= settings.COMPARE_MAX_ITEMS:
        message = f"Você pode comparar até {settings.COMPARE_MAX_ITEMS} imóveis. Remova um para adicionar outro."
    else:
        ids.append(prop.pk)
        added = True
        message = "Adicionado ao comparador."
    request.session["compare"] = ids
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "added": added, "count": len(ids), "message": message,
                             "in_compare": prop.pk in ids})
    messages.info(request, message)
    return redirect(request.POST.get("back") if str(request.POST.get("back", "")).startswith("/")
                    and not str(request.POST.get("back", "")).startswith("//") else reverse("website:compare"))


@require_POST
def compare_clear(request):
    request.session["compare"] = []
    return redirect("website:compare")


# --------------------------------------------------------------------------- SEO / erros
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /painel/",
        "Disallow: /django-admin/",
        "Disallow: /minha-conta/",
        "Disallow: /conta/",
        "Disallow: /api/",
        "Allow: /",
        f"Sitemap: {settings.SITE_URL}/sitemap.xml",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain")


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    # Sem contexto de requisição: a página de erro não depende do banco de dados.
    from django.template import loader

    return HttpResponse(loader.get_template("500.html").render(), status=500)

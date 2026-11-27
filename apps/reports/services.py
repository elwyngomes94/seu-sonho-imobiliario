"""Indicadores do painel e relatórios comerciais/financeiros."""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncMonth, TruncWeek
from django.utils import timezone

from apps.appointments.models import Appointment
from apps.brokers.models import Broker
from apps.clients.models import Client
from apps.crm.models import Opportunity
from apps.crm.services import funnel_summary
from apps.leads.models import BuyIntent, ContactRequest, SellRequest
from apps.properties.models import Property
from apps.proposals.models import Proposal

MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def _month_keys(n: int = 12) -> list[dt.date]:
    today = timezone.localdate().replace(day=1)
    keys = []
    y, m = today.year, today.month
    for _ in range(n):
        keys.append(dt.date(y, m, 1))
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return list(reversed(keys))


def _label(d: dt.date) -> str:
    return f"{MONTHS_PT[d.month - 1]}/{str(d.year)[2:]}"


def _series_by_month(qs, date_field: str, n: int = 12, value=None) -> list:
    start = _month_keys(n)[0]
    qs = qs.filter(**{f"{date_field}__date__gte": start}) if date_field.endswith("_at") else \
        qs.filter(**{f"{date_field}__gte": start})
    agg = Sum(value) if value else Count("pk")
    rows = qs.annotate(m=TruncMonth(date_field)).values("m").annotate(v=agg).values_list("m", "v")
    data = {}
    for m, v in rows:
        if m is None:
            continue
        key = m.date() if isinstance(m, dt.datetime) else m
        data[key.replace(day=1)] = float(v or 0)
    return [data.get(k, 0) for k in _month_keys(n)]


def scope_for(broker=None):
    """Querysets base, filtrados pelo corretor quando informado."""
    props = Property.objects.all()
    clients = Client.objects.filter(is_anonymized=False)
    appts = Appointment.objects.all()
    proposals = Proposal.objects.all()
    opps = Opportunity.objects.all()
    if broker is not None:
        props = props.filter(broker=broker)
        clients = clients.filter(broker=broker)
        appts = appts.filter(broker=broker)
        proposals = proposals.filter(broker=broker)
        opps = opps.filter(broker=broker)
    return props, clients, appts, proposals, opps


def kpis(broker=None) -> dict:
    props, clients, appts, proposals, opps = scope_for(broker)
    today = timezone.localdate()
    week_ago = timezone.now() - dt.timedelta(days=7)
    status_counts = dict(props.values_list("status").annotate(n=Count("pk")).values_list("status", "n"))
    S = Property.Status
    return {
        "total_properties": sum(status_counts.values()),
        "published": status_counts.get(S.PUBLISHED, 0),
        "sold": status_counts.get(S.SOLD, 0),
        "rented": status_counts.get(S.RENTED, 0),
        "available": status_counts.get(S.PUBLISHED, 0),
        "reserved": status_counts.get(S.RESERVED, 0),
        "pending_approval": status_counts.get(S.PENDING, 0),
        "brokers": Broker.objects.active().count(),
        "clients": clients.count(),
        "new_leads": clients.filter(created_at__gte=week_ago).count(),
        "visits_scheduled": appts.filter(status__in=Appointment.ACTIVE_STATUSES, date__gte=today).count(),
        "visits_done": appts.filter(status=Appointment.Status.DONE).count(),
        "visits_pending": appts.filter(status=Appointment.Status.PENDING).count(),
        "proposals_open": proposals.filter(status__in=Proposal.OPEN_STATUSES).count(),
        "sales_done": opps.filter(stage=Opportunity.Stage.WON).count(),
        "sell_requests_new": SellRequest.objects.filter(status=SellRequest.Status.NEW).count()
        if broker is None else SellRequest.objects.filter(broker=broker).exclude(
            status__in=[SellRequest.Status.CAPTURED, SellRequest.Status.REFUSED]).count(),
        "buy_intents_active": BuyIntent.objects.filter(is_active=True).count() if broker is None
        else BuyIntent.objects.filter(is_active=True, broker=broker).count(),
        "contacts_pending": ContactRequest.objects.filter(handled=False).count() if broker is None
        else ContactRequest.objects.filter(handled=False, broker=broker).count(),
    }


def charts(broker=None) -> dict:
    props, clients, appts, proposals, opps = scope_for(broker)
    months = _month_keys(12)
    # visitas por semana (últimas 12 semanas)
    start_week = timezone.localdate() - dt.timedelta(weeks=11, days=timezone.localdate().weekday())
    week_rows = appts.filter(date__gte=start_week).exclude(status=Appointment.Status.CANCELED) \
        .annotate(w=TruncWeek("date")).values("w").annotate(n=Count("pk")).values_list("w", "n")
    week_map = {(w.date() if isinstance(w, dt.datetime) else w): n for w, n in week_rows if w}
    weeks = [start_week + dt.timedelta(weeks=i) for i in range(12)]
    source_labels = dict(Client.Source.choices)
    sources = clients.values("source").annotate(n=Count("pk")).order_by("-n")
    funnel = funnel_summary(opps)
    perf = broker_performance() if broker is None else [r for r in broker_performance() if r["broker"] == broker]
    accepted = proposals.filter(status=Proposal.Status.ACCEPTED)
    return {
        "months": [_label(m) for m in months],
        "properties_per_month": _series_by_month(props, "created_at"),
        "sales_per_month": _series_by_month(opps.filter(stage=Opportunity.Stage.WON), "closed_at"),
        "sales_value_per_month": _series_by_month(accepted, "closed_at", value="current_value"),
        "weeks": [w.strftime("%d/%m") for w in weeks],
        "visits_per_week": [week_map.get(w, 0) for w in weeks],
        "leads_by_source": {"labels": [source_labels.get(r["source"], r["source"]) for r in sources],
                            "values": [r["n"] for r in sources]},
        "funnel": {"labels": [label for _, label in Opportunity.Stage.choices],
                   "values": [funnel["counts"][s] for s in Opportunity.STAGE_ORDER]},
        "conversion_rate": funnel["conversion_rate"],
        "lead_to_win": funnel["lead_to_win"],
        "brokers": {"labels": [r["broker"].first_name for r in perf],
                    "visits": [r["visits_done"] for r in perf],
                    "proposals": [r["proposals"] for r in perf],
                    "won": [r["won"] for r in perf]},
    }


def broker_performance() -> list[dict]:
    rows = Broker.objects.active().annotate(
        n_properties=Count("properties", filter=Q(properties__status__in=Property.PUBLIC_STATUSES), distinct=True),
        n_clients=Count("clients", distinct=True),
    )
    visits = dict(Appointment.objects.filter(status=Appointment.Status.DONE).values_list("broker")
                  .annotate(n=Count("pk")).values_list("broker", "n"))
    props_ = dict(Proposal.objects.values_list("broker").annotate(n=Count("pk")).values_list("broker", "n"))
    won = dict(Opportunity.objects.filter(stage=Opportunity.Stage.WON).values_list("broker")
               .annotate(n=Count("pk")).values_list("broker", "n"))
    lost = dict(Opportunity.objects.filter(stage=Opportunity.Stage.LOST).values_list("broker")
                .annotate(n=Count("pk")).values_list("broker", "n"))
    volume = dict(Proposal.objects.filter(status=Proposal.Status.ACCEPTED).values_list("broker")
                  .annotate(v=Sum("current_value")).values_list("broker", "v"))
    result = []
    for b in rows:
        w, lo = won.get(b.pk, 0), lost.get(b.pk, 0)
        result.append({
            "broker": b, "properties": b.n_properties, "clients": b.n_clients, "visits_done": visits.get(b.pk, 0),
            "proposals": props_.get(b.pk, 0), "won": w, "lost": lo,
            "conversion": round(w / (w + lo) * 100, 1) if (w + lo) else 0.0,
            "volume": volume.get(b.pk) or Decimal("0"),
        })
    result.sort(key=lambda r: (-r["won"], -float(r["volume"]), -r["visits_done"]))
    return result


def most_viewed(limit: int = 10, broker=None):
    qs = Property.objects.public()
    if broker is not None:
        qs = qs.filter(broker=broker)
    return qs.order_by("-views_count").select_related("broker")[:limit]


def financial_summary(year: int | None = None) -> dict:
    year = year or timezone.localdate().year
    accepted = Proposal.objects.filter(status=Proposal.Status.ACCEPTED, closed_at__year=year)
    sales = accepted.filter(kind=Proposal.Kind.COMPRA)
    rents = accepted.filter(kind=Proposal.Kind.LOCACAO)
    vgv = sales.aggregate(s=Sum("current_value"))["s"] or Decimal("0")
    rent_total = rents.aggregate(s=Sum("current_value"))["s"] or Decimal("0")
    rate_sale = Decimal(str(settings.COMMISSION_RATE_SALE))
    rate_rent = Decimal(str(settings.COMMISSION_RATE_RENT))
    by_month = []
    for m in range(1, 13):
        s = sales.filter(closed_at__month=m).aggregate(v=Sum("current_value"))["v"] or Decimal("0")
        r = rents.filter(closed_at__month=m).aggregate(v=Sum("current_value"))["v"] or Decimal("0")
        by_month.append({"month": MONTHS_PT[m - 1], "sales": s, "rents": r,
                         "commission": (s * rate_sale + r * rate_rent).quantize(Decimal("1"))})
    return {
        "year": year, "vgv": vgv, "sales_count": sales.count(), "rent_total": rent_total,
        "rent_count": rents.count(), "commission_sales": (vgv * rate_sale).quantize(Decimal("1")),
        "commission_rents": (rent_total * rate_rent).quantize(Decimal("1")),
        "commission_total": (vgv * rate_sale + rent_total * rate_rent).quantize(Decimal("1")),
        "avg_ticket": (vgv / sales.count()).quantize(Decimal("1")) if sales.count() else Decimal("0"),
        "by_month": by_month, "rate_sale": rate_sale * 100, "rate_rent": rate_rent,
    }

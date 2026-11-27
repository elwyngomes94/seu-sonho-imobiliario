import datetime as dt

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from apps.core.audit import log_activity
from apps.core.models import ActivityLog
from apps.core.permissions import BrokerScopedMixin

from . import services
from .forms import AppointmentPanelForm, CancelForm, DoneForm, RescheduleForm
from .models import Appointment

Status = Appointment.Status


class CalendarView(BrokerScopedMixin, TemplateView):
    template_name = "panel/appointments/calendar.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_colors"] = [(value, label, Appointment.STATUS_COLORS[value])
                                for value, label in Status.choices]
        today = timezone.localdate()
        ctx["today_list"] = self.scope(Appointment.objects.filter(date=today)).select_related(
            "property", "broker").order_by("time")
        ctx["pending_count"] = self.scope(Appointment.objects.filter(status=Status.PENDING)).count()
        if self.is_admin:
            from apps.brokers.models import Broker

            ctx["brokers"] = Broker.objects.active()
        return ctx


class CalendarEventsView(BrokerScopedMixin, View):
    """Fonte JSON para o FullCalendar."""

    def get(self, request):
        start = parse_datetime(request.GET.get("start", "") or "") or None
        end = parse_datetime(request.GET.get("end", "") or "") or None
        qs = self.scope(Appointment.objects.select_related("property", "broker"))
        if start:
            qs = qs.filter(date__gte=start.date())
        if end:
            qs = qs.filter(date__lte=end.date())
        if request.GET.get("broker") and self.is_admin:
            qs = qs.filter(broker_id=request.GET["broker"])
        if request.GET.get("hide_canceled") == "1":
            qs = qs.exclude(status=Status.CANCELED)
        events = [{
            "id": a.pk,
            "title": f"{a.property.code} • {a.name}",
            "start": dt.datetime.combine(a.date, a.time).isoformat(),
            "end": (dt.datetime.combine(a.date, a.time) + (a.end - a.start)).isoformat(),
            "color": a.color,
            "url": f"/painel/visitas/{a.pk}/",
            "extendedProps": {"status": a.get_status_display(), "broker": str(a.broker or "—"),
                              "property": a.property.title},
        } for a in qs[:1000]]
        return JsonResponse(events, safe=False)


class AppointmentListView(BrokerScopedMixin, ListView):
    model = Appointment
    template_name = "panel/appointments/list.html"
    context_object_name = "appointments"
    paginate_by = 30

    def get_queryset(self):
        qs = super().get_queryset().select_related("property", "broker", "client")
        g = self.request.GET
        if g.get("status") in Status.values:
            qs = qs.filter(status=g["status"])
        period = g.get("period", "upcoming")
        today = timezone.localdate()
        if period == "upcoming":
            qs = qs.filter(date__gte=today).order_by("date", "time")
        elif period == "past":
            qs = qs.filter(date__lt=today).order_by("-date", "-time")
        else:
            qs = qs.order_by("-date", "-time")
        if g.get("q"):
            q = g["q"]
            qs = qs.filter(Q(name__icontains=q) | Q(property__code__icontains=q) | Q(phone__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["statuses"] = Status.choices
        ctx["period"] = self.request.GET.get("period", "upcoming")
        return ctx


class AppointmentDetailView(BrokerScopedMixin, DetailView):
    model = Appointment
    template_name = "panel/appointments/detail.html"
    context_object_name = "appt"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        a = self.object
        ctx["events"] = a.events.select_related("user")
        ctx["reschedule_form"] = kwargs.get("reschedule_form") or RescheduleForm(
            initial={"date": a.date, "time": a.time})
        ctx["cancel_form"] = CancelForm()
        ctx["done_form"] = DoneForm(instance=a)
        ctx["conflicts"] = services.broker_conflicts(a.broker, a.date, a.time, exclude_pk=a.pk) \
            if a.is_active else []
        return ctx


class AppointmentActionView(BrokerScopedMixin, View):
    """Aprovar, recusar, reagendar, cancelar e registrar visita realizada."""

    def post(self, request, pk, action):
        appt = get_object_or_404(self.scope(Appointment.objects.select_related("property", "broker")), pk=pk)
        try:
            if action == "confirm":
                if not appt.is_active:
                    raise ValidationError("Esta visita não pode mais ser confirmada.")
                conflicts = services.broker_conflicts(appt.broker, appt.date, appt.time, exclude_pk=appt.pk)
                if conflicts.filter(status=Status.CONFIRMED).exists():
                    raise ValidationError("Já existe outra visita confirmada para este horário.")
                services.change_status(appt, Status.CONFIRMED, user=request.user, note="Visita confirmada.")
                messages.success(request, "Visita confirmada. O cliente foi notificado.")
            elif action in ("refuse", "cancel"):
                form = CancelForm(request.POST)
                reason = form.data.get("reason", "")[:255]
                label = "Recusada" if action == "refuse" else "Cancelada"
                services.change_status(appt, Status.CANCELED, user=request.user,
                                       note=f"{label} pela equipe. {reason}".strip())
                messages.success(request, f"Visita {label.lower()}. O cliente foi notificado.")
            elif action == "reschedule":
                form = RescheduleForm(request.POST)
                if not form.is_valid():
                    return render(request, AppointmentDetailView.template_name,
                                  self._ctx(appt, reschedule_form=form))
                services.reschedule(appt, form.cleaned_data["date"], form.cleaned_data["time"], user=request.user,
                                    note=form.cleaned_data["note"])
                messages.success(request, "Visita reagendada. O cliente foi notificado.")
            elif action == "done":
                form = DoneForm(request.POST, instance=appt)
                if form.is_valid():
                    form.save()
                services.change_status(appt, Status.DONE, user=request.user, note="Visita realizada.")
                messages.success(request, "Visita registrada como realizada.")
            elif action == "notes":
                appt.internal_notes = request.POST.get("internal_notes", "")
                appt.save(update_fields=["internal_notes", "updated_at"])
                messages.success(request, "Observações salvas.")
            else:
                messages.error(request, "Ação inválida.")
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        log_activity(request, ActivityLog.Action.STATUS, appt, f"Ação: {action}")
        return redirect("panel_appointments:detail", pk=appt.pk)

    def _ctx(self, appt, **extra):
        return {
            "appt": appt, "events": appt.events.all(), "cancel_form": CancelForm(), "done_form": DoneForm(instance=appt),
            "is_admin": self.is_admin, "conflicts": [], **extra,
        }


class AppointmentCreateView(BrokerScopedMixin, View):
    template_name = "panel/appointments/form.html"

    def get(self, request):
        initial = {}
        if request.GET.get("property"):
            initial["property"] = request.GET["property"]
        form = AppointmentPanelForm(initial=initial, broker=self.broker, is_admin=self.is_admin)
        return render(request, self.template_name, {"form": form, "is_admin": self.is_admin})

    def post(self, request):
        form = AppointmentPanelForm(request.POST, broker=self.broker, is_admin=self.is_admin)
        if form.is_valid():
            d = form.cleaned_data
            broker = d.get("broker") if self.is_admin else self.broker
            try:
                appt = services.create_appointment(
                    property=d["property"], name=d["name"], phone=d["phone"], email=d["email"], date=d["date"],
                    time=d["time"], notes=d["notes"], broker=broker or d["property"].broker, user=request.user,
                    source="telefone", enforce_business_hours=False,
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                if d.get("internal_notes"):
                    appt.internal_notes = d["internal_notes"]
                    appt.save(update_fields=["internal_notes"])
                services.change_status(appt, Status.CONFIRMED, user=request.user,
                                       note="Agendada pela equipe e já confirmada.")
                log_activity(request, ActivityLog.Action.CREATE, appt)
                messages.success(request, "Visita agendada e confirmada.")
                return redirect("panel_appointments:detail", pk=appt.pk)
        return render(request, self.template_name, {"form": form, "is_admin": self.is_admin})


class SlotsView(BrokerScopedMixin, View):
    def get(self, request):
        from apps.properties.models import Property

        date = parse_date(request.GET.get("date", "") or "")
        prop = Property.objects.filter(pk=request.GET.get("property") or 0).select_related("broker").first()
        if not date or not prop:
            return JsonResponse({"slots": []})
        return JsonResponse({"slots": services.available_slots(prop.broker, date)})

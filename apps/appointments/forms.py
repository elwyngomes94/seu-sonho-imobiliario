from django import forms
from django.utils import timezone

from apps.core.forms import BootstrapFormMixin, DateInput, HoneypotMixin, TimeInput, consent_field
from apps.core.validators import validate_phone

from .models import Appointment


class VisitRequestForm(HoneypotMixin, BootstrapFormMixin, forms.Form):
    """Formulário público de agendamento (otimizado para celular)."""

    name = forms.CharField(label="Seu nome", max_length=150,
                           widget=forms.TextInput(attrs={"autocomplete": "name"}))
    phone = forms.CharField(label="WhatsApp / telefone", max_length=20,
                            widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "tel",
                                                          "data-mask": "phone"}))
    email = forms.EmailField(label="E-mail", required=False,
                             widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    date = forms.DateField(label="Data pretendida", widget=DateInput(attrs={"data-slots-date": "1"}))
    time = forms.TimeField(label="Horário pretendido", widget=forms.Select(attrs={"data-slots-time": "1"}))
    notes = forms.CharField(label="Observações", required=False,
                            widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Algo que devemos saber?"}))
    consent = consent_field()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].widget.attrs["min"] = timezone.localdate().isoformat()
        # As opções de horário são carregadas por JavaScript conforme a disponibilidade do corretor.
        selected = self.data.get("time") if self.is_bound else None
        self.fields["time"].widget.choices = [("", "Escolha a data primeiro")] + (
            [(selected, selected)] if selected else [])

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        validate_phone(value)
        return value

    def clean_date(self):
        value = self.cleaned_data["date"]
        if value < timezone.localdate():
            raise forms.ValidationError("Escolha uma data a partir de hoje.")
        return value


class AppointmentPanelForm(BootstrapFormMixin, forms.ModelForm):
    """Agendamento manual pela equipe (ex.: cliente ligou)."""

    class Meta:
        model = Appointment
        fields = ["property", "broker", "name", "phone", "email", "date", "time", "notes", "internal_notes"]
        widgets = {"date": DateInput(), "time": TimeInput(), "notes": forms.Textarea(attrs={"rows": 2}),
                   "internal_notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, broker=None, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.properties.models import Property

        props = Property.objects.public()
        if not is_admin and broker is not None:
            props = props.filter(broker=broker)
            self.fields.pop("broker")
        self.fields["property"].queryset = props
        if "broker" in self.fields:
            self.fields["broker"].required = False
            self.fields["broker"].help_text = "Em branco: corretor responsável pelo imóvel."


class RescheduleForm(BootstrapFormMixin, forms.Form):
    date = forms.DateField(label="Nova data", widget=DateInput())
    time = forms.TimeField(label="Novo horário", widget=TimeInput())
    note = forms.CharField(label="Observação", required=False)


class CancelForm(BootstrapFormMixin, forms.Form):
    reason = forms.CharField(label="Motivo", max_length=255, required=False)


class DoneForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ["feedback", "client_rating"]
        widgets = {"feedback": forms.Textarea(attrs={"rows": 3})}

    def clean_client_rating(self):
        value = self.cleaned_data.get("client_rating")
        if value is not None and not 1 <= value <= 5:
            raise forms.ValidationError("Informe de 1 a 5.")
        return value

from django import forms

from apps.core.forms import BootstrapFormMixin, HoneypotMixin, MultipleFileField, consent_field
from apps.core.validators import validate_image_file, validate_phone
from apps.properties.models import Feature

from .models import BuyIntent, SellRequest

MAX_SELL_PHOTOS = 20


class ContactForm(HoneypotMixin, BootstrapFormMixin, forms.Form):
    name = forms.CharField(label="Nome", max_length=150, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    email = forms.EmailField(label="E-mail", widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    phone = forms.CharField(label="Telefone / WhatsApp", max_length=20,
                            widget=forms.TextInput(attrs={"inputmode": "tel", "data-mask": "phone"}))
    message = forms.CharField(label="Mensagem", widget=forms.Textarea(attrs={"rows": 3}))
    consent = consent_field()

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        validate_phone(value)
        return value


class PropertyInfoForm(ContactForm):
    def __init__(self, *args, property=None, **kwargs):
        super().__init__(*args, **kwargs)
        if property is not None:
            self.fields["message"].initial = (
                f"Olá! Tenho interesse no imóvel {property.code} — {property.title}. Gostaria de mais informações.")


class SellRequestForm(HoneypotMixin, BootstrapFormMixin, forms.ModelForm):
    photos = MultipleFileField(label="Fotografias do imóvel",
                               help_text=f"Até {MAX_SELL_PHOTOS} fotos (JPG, PNG ou WEBP).")
    consent = consent_field()

    class Meta:
        model = SellRequest
        fields = ["name", "phone", "whatsapp", "email", "property_type", "purpose", "address", "city", "state",
                  "neighborhood", "zipcode", "desired_price", "area", "bedrooms", "bathrooms", "parking_spaces",
                  "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "Conte os diferenciais do imóvel..."}),
            "phone": forms.TextInput(attrs={"inputmode": "tel", "data-mask": "phone"}),
            "whatsapp": forms.TextInput(attrs={"inputmode": "tel", "data-mask": "phone"}),
            "zipcode": forms.TextInput(attrs={"inputmode": "numeric", "data-cep": "1"}),
            "desired_price": forms.NumberInput(attrs={"step": "1000", "min": "0"}),
        }

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        validate_phone(value)
        return value

    def clean_photos(self):
        files = self.cleaned_data.get("photos") or []
        if len(files) > MAX_SELL_PHOTOS:
            raise forms.ValidationError(f"Envie no máximo {MAX_SELL_PHOTOS} fotos.")
        for f in files:
            validate_image_file(f)
        return files

    def model_data(self) -> dict:
        return {k: v for k, v in self.cleaned_data.items() if k in self.Meta.fields}


class BuyIntentForm(HoneypotMixin, BootstrapFormMixin, forms.ModelForm):
    features = forms.ModelMultipleChoiceField(label="Características desejadas", queryset=Feature.objects.all(),
                                              required=False, widget=forms.CheckboxSelectMultiple)
    consent = consent_field()

    class Meta:
        model = BuyIntent
        fields = ["name", "phone", "whatsapp", "email", "purpose", "city", "neighborhoods", "property_type",
                  "min_price", "max_price", "bedrooms", "parking_spaces", "wants_pool", "notes", "timeframe"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 3}),
            "phone": forms.TextInput(attrs={"inputmode": "tel", "data-mask": "phone"}),
            "whatsapp": forms.TextInput(attrs={"inputmode": "tel", "data-mask": "phone"}),
            "neighborhoods": forms.TextInput(attrs={"placeholder": "Ex.: Centro, Jardim América"}),
            "min_price": forms.NumberInput(attrs={"step": "1000", "min": "0"}),
            "max_price": forms.NumberInput(attrs={"step": "1000", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["property_type"].required = False
        self.fields["property_type"].choices = [("", "Qualquer tipo")] + list(self.fields["property_type"].choices)[1:]

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        validate_phone(value)
        return value

    def clean(self):
        data = super().clean()
        lo, hi = data.get("min_price"), data.get("max_price")
        if lo and hi and lo > hi:
            self.add_error("max_price", "O valor máximo deve ser maior que o mínimo.")
        return data

    def model_data(self) -> dict:
        return {k: v for k, v in self.cleaned_data.items() if k in self.Meta.fields}


class SellStatusForm(BootstrapFormMixin, forms.Form):
    status = forms.ChoiceField(label="Status", choices=SellRequest.Status.choices)
    broker = forms.ModelChoiceField(label="Encaminhar para corretor", queryset=None, required=False)
    evaluation_at = forms.DateTimeField(label="Avaliação agendada para", required=False,
                                        widget=forms.DateTimeInput(attrs={"type": "datetime-local"},
                                                                   format="%Y-%m-%dT%H:%M"))
    note = forms.CharField(label="Registro do atendimento", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.brokers.models import Broker

        self.fields["broker"].queryset = Broker.objects.active()


class BuyIntentPanelForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = BuyIntent
        fields = ["name", "phone", "whatsapp", "email", "purpose", "city", "neighborhoods", "property_type",
                  "min_price", "max_price", "bedrooms", "parking_spaces", "features", "wants_pool", "notes",
                  "timeframe", "broker", "is_active"]
        widgets = {"features": forms.CheckboxSelectMultiple, "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_admin:
            self.fields.pop("broker")

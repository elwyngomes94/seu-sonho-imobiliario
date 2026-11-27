"""Utilitários de formulários: estilo Bootstrap, anti-spam e consentimento LGPD."""
from __future__ import annotations

from django import forms
from django.utils.safestring import mark_safe

from .models import SiteSettings, Testimonial


class BootstrapFormMixin:
    """Aplica classes do Bootstrap 5 a todos os widgets."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                css = "form-check-input"
            elif isinstance(widget, (forms.CheckboxSelectMultiple, forms.RadioSelect)):
                css = ""
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            elif isinstance(widget, forms.ClearableFileInput) or isinstance(widget, forms.FileInput):
                css = "form-control"
            else:
                css = "form-control"
            if css:
                existing = widget.attrs.get("class", "")
                widget.attrs["class"] = f"{existing} {css}".strip()
            if field.required and not isinstance(widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple,
                                                          forms.FileInput)):
                widget.attrs.setdefault("required", "required")

    def full_clean(self):
        super().full_clean()
        for name in getattr(self, "_errors", None) or {}:
            if name in self.fields:
                widget = self.fields[name].widget
                widget.attrs["class"] = f"{widget.attrs.get('class', '')} is-invalid".strip()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Campo para envio de várias imagens de uma vez."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True, "accept": "image/*"}))
        kwargs.setdefault("required", False)
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_clean(d, initial) for d in data if d]
        return [single_clean(data, initial)] if data else []


class HoneypotMixin(forms.Form):
    """Campo invisível: robôs preenchem, pessoas não."""

    website = forms.CharField(required=False, label="Deixe em branco",
                              widget=forms.TextInput(attrs={"autocomplete": "off", "tabindex": "-1"}))

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("Envio identificado como automático.")
        return ""


def consent_field() -> forms.BooleanField:
    return forms.BooleanField(
        required=True,
        # Caminho fixo: evita resolver URLs durante a importação dos módulos (urlconf ainda carregando).
        label=mark_safe(
            'Li e concordo com a <a href="/politica-de-privacidade/" target="_blank" rel="noopener">'
            "Política de Privacidade</a> e autorizo o tratamento dos meus dados para este atendimento."
        ),
        error_messages={"required": "É necessário aceitar a Política de Privacidade para continuar."},
    )


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, attrs=None, format="%Y-%m-%d"):
        super().__init__(attrs=attrs, format=format)


class TimeInput(forms.TimeInput):
    input_type = "time"

    def __init__(self, attrs=None, format="%H:%M"):
        super().__init__(attrs=attrs, format=format)


class SiteSettingsForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = "__all__"
        widgets = {"about_text": forms.Textarea(attrs={"rows": 6})}


class TestimonialForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["name", "city", "text", "rating", "photo", "consent_to_publish", "is_active", "order"]
        widgets = {"text": forms.Textarea(attrs={"rows": 4})}

    def clean_rating(self):
        rating = self.cleaned_data["rating"]
        if not 1 <= rating <= 5:
            raise forms.ValidationError("A nota deve estar entre 1 e 5.")
        return rating

    def clean(self):
        data = super().clean()
        if data.get("is_active") and not data.get("consent_to_publish"):
            self.add_error("consent_to_publish", "Só publique depoimentos com autorização do cliente (LGPD).")
        return data

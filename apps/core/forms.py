"""Utilitários de formulários: estilo Bootstrap, anti-spam e consentimento LGPD."""
from __future__ import annotations

import re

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
    """Formulário das informações do site, agrupado em seções no painel."""

    SECTIONS = [
        ("empresa", "Empresa", "bi-building", "Nome, slogan e dados legais que aparecem no topo e no rodapé.",
         ["company_name", "slogan", "creci", "cnpj", "years_experience"]),
        ("contato", "Contato e atendimento", "bi-telephone", "Telefone, WhatsApp, e-mail e endereço mostrados "
         "no rodapé, na página de contato e no botão flutuante do WhatsApp.",
         ["phone", "whatsapp", "email", "business_hours", "address", "city", "state"]),
        ("redes", "Redes sociais", "bi-share", "Deixe em branco as redes que a imobiliária não usa: o ícone some do site.",
         ["instagram", "facebook", "linkedin", "youtube", "tiktok"]),
        ("inicio", "Página inicial (banner)", "bi-image", "O primeiro bloco que o visitante vê ao abrir o site.",
         ["hero_title", "hero_subtitle", "hero_image"]),
        ("sobre", "Sobre a imobiliária", "bi-info-circle", "Texto da seção institucional da página inicial e da "
         "página \"A imobiliária\".",
         ["about_title", "about_text"]),
        ("seo", "Google e SEO", "bi-google", "Códigos fornecidos pelo Google Analytics e pelo Search Console.",
         ["google_analytics_id", "google_site_verification"]),
        ("lgpd", "Privacidade (LGPD)", "bi-shield-check", "Encarregado de dados mostrado na Política de Privacidade.",
         ["dpo_name", "dpo_email"]),
    ]

    class Meta:
        model = SiteSettings
        fields = "__all__"
        widgets = {
            "about_text": forms.Textarea(attrs={"rows": 7}),
            "hero_subtitle": forms.Textarea(attrs={"rows": 2}),
        }
        help_texts = {
            "hero_title": "A última frase fica destacada em dourado. Ex.: \"Encontre seu lugar. Realize seu sonho.\"",
            "hero_image": "Foto horizontal, de preferência 1920×1080 px, JPG ou WebP com até 4 MB.",
            "about_text": "Use uma linha em branco para separar parágrafos.",
            "cnpj": "Ex.: 12.345.678/0001-90",
            "state": "Sigla com 2 letras. Ex.: SP",
            "google_analytics_id": "Ex.: G-ABC123XYZ",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        placeholders = {
            "phone": "(19) 3333-4444", "email": "contato@suaimobiliaria.com.br",
            "instagram": "https://instagram.com/suaimobiliaria", "facebook": "https://facebook.com/suaimobiliaria",
            "linkedin": "https://linkedin.com/company/suaimobiliaria", "youtube": "https://youtube.com/@suaimobiliaria",
            "tiktok": "https://tiktok.com/@suaimobiliaria", "address": "Rua, número, bairro",
        }
        for name, text in placeholders.items():
            if name in self.fields:
                self.fields[name].widget.attrs.setdefault("placeholder", text)
        if "state" in self.fields:
            self.fields["state"].widget.attrs.update({"maxlength": "2", "style": "text-transform:uppercase"})

    def clean_whatsapp(self):
        digits = "".join(ch for ch in self.cleaned_data.get("whatsapp", "") if ch.isdigit())
        if digits and not 12 <= len(digits) <= 13:
            raise forms.ValidationError("Informe DDI + DDD + número, só com números. Ex.: 5519999999999")
        return digits

    def clean_state(self):
        state = (self.cleaned_data.get("state") or "").strip().upper()
        if state and (len(state) != 2 or not state.isalpha()):
            raise forms.ValidationError("Use a sigla do estado com 2 letras.")
        return state

    def clean_google_analytics_id(self):
        value = (self.cleaned_data.get("google_analytics_id") or "").strip().upper()
        if value and not re.fullmatch(r"G-[A-Z0-9]{4,20}", value):
            raise forms.ValidationError("O código do Google Analytics começa com G-. Ex.: G-ABC123XYZ")
        return value

    def sections(self):
        """Seções com seus campos já vinculados, para o template do painel."""
        used = set()
        result = []
        for key, title, icon, desc, names in self.SECTIONS:
            fields = [self[n] for n in names if n in self.fields]
            used.update(names)
            result.append({"key": key, "title": title, "icon": icon, "desc": desc, "fields": fields,
                           "has_errors": any(f.errors for f in fields)})
        extra = [self[n] for n in self.fields if n not in used]
        if extra:
            result.append({"key": "outros", "title": "Outros", "icon": "bi-sliders", "desc": "", "fields": extra,
                           "has_errors": any(f.errors for f in extra)})
        return result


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

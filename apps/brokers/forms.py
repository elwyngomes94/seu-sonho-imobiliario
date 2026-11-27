from django import forms
from django.contrib.auth import get_user_model, password_validation

from apps.core.forms import BootstrapFormMixin
from apps.core.validators import validate_phone

from .models import Broker, BrokerTimeOff

User = get_user_model()


class BrokerForm(BootstrapFormMixin, forms.ModelForm):
    access_password = forms.CharField(
        label="Senha de acesso ao sistema", required=False, widget=forms.PasswordInput(render_value=False),
        help_text="Informe para criar/alterar o acesso individual do corretor (login com o e-mail acima).",
    )

    class Meta:
        model = Broker
        fields = ["full_name", "photo", "creci", "phone", "whatsapp", "email", "bio", "specialties", "region",
                  "is_active", "show_on_website", "can_create_properties", "can_publish_properties", "order"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 5})}

    def clean_phone(self):
        value = self.cleaned_data["phone"]
        validate_phone(value)
        return value

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        qs = User.objects.filter(email__iexact=email)
        if self.instance.user_id:
            qs = qs.exclude(pk=self.instance.user_id)
        existing = qs.first()
        if existing is not None:
            if existing.role != User.Role.BROKER:
                raise forms.ValidationError("Este e-mail pertence a um usuário com outro perfil.")
            other = getattr(existing, "broker_profile", None)
            if other is not None and other.pk != self.instance.pk:
                raise forms.ValidationError("Este e-mail já está vinculado a outro corretor.")
        return email

    def clean_access_password(self):
        pwd = self.cleaned_data.get("access_password")
        if pwd:
            password_validation.validate_password(pwd)
        return pwd

    def save(self, commit=True):
        broker = super().save(commit=False)
        pwd = self.cleaned_data.get("access_password")
        user = broker.user
        if user is None and pwd:
            user = User.objects.filter(email__iexact=broker.email, role=User.Role.BROKER).first()
            if user is None:
                parts = broker.full_name.split()
                user = User(email=broker.email, first_name=parts[0] if parts else "",
                            last_name=" ".join(parts[1:]), role=User.Role.BROKER)
        if user is not None:
            user.email = broker.email
            user.phone = broker.phone
            user.whatsapp = broker.whatsapp
            user.is_active = broker.is_active
            user.role = User.Role.BROKER
            if pwd:
                user.set_password(pwd)
            user.save()
            broker.user = user
        if commit:
            broker.save()
        return broker


class BrokerProfileForm(BootstrapFormMixin, forms.ModelForm):
    """Dados que o próprio corretor pode atualizar."""

    class Meta:
        model = Broker
        fields = ["photo", "phone", "whatsapp", "bio", "specialties", "region"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 5})}


class BrokerTimeOffForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = BrokerTimeOff
        fields = ["broker", "start", "end", "reason"]
        widgets = {
            "start": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "end": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        }

    def clean(self):
        data = super().clean()
        if data.get("start") and data.get("end") and data["end"] <= data["start"]:
            self.add_error("end", "O fim deve ser posterior ao início.")
        return data

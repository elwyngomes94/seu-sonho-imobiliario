from django import forms

from apps.core.forms import BootstrapFormMixin

from .models import Client


class ClientForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Client
        fields = ["name", "email", "phone", "whatsapp", "document", "city", "interest_type", "source", "broker",
                  "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_admin:
            self.fields.pop("broker")

    def clean(self):
        data = super().clean()
        if not (data.get("email") or data.get("phone") or data.get("whatsapp")):
            raise forms.ValidationError("Informe ao menos um meio de contato (e-mail, telefone ou WhatsApp).")
        return data

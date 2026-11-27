from django import forms

from apps.core.forms import BootstrapFormMixin

from .models import Interaction, Opportunity


class OpportunityForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = ["client", "property", "broker", "title", "stage", "source", "expected_value", "lost_reason"]

    def __init__(self, *args, broker=None, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_admin:
            self.fields.pop("broker")
            if broker is not None:
                self.fields["client"].queryset = self.fields["client"].queryset.filter(broker=broker)
                self.fields["property"].queryset = self.fields["property"].queryset.filter(broker=broker)


class InteractionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Interaction
        fields = ["kind", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3, "placeholder": "Resumo do atendimento..."})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [c for c in Interaction.Kind.choices if c[0] != Interaction.Kind.SYSTEM]

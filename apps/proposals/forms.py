from django import forms

from apps.core.forms import BootstrapFormMixin, DateInput
from apps.core.validators import validate_document_file

from .models import Proposal, ProposalEvent


class ProposalForm(BootstrapFormMixin, forms.ModelForm):
    document = forms.FileField(label="Anexar documento", required=False, validators=[validate_document_file],
                               help_text="PDF, imagem ou DOC (ex.: proposta assinada, comprovantes).")

    class Meta:
        model = Proposal
        fields = ["property", "client", "broker", "kind", "listed_value", "offered_value", "down_payment",
                  "payment_method", "conditions", "valid_until"]
        widgets = {"conditions": forms.Textarea(attrs={"rows": 4}), "valid_until": DateInput()}

    def __init__(self, *args, broker=None, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["listed_value"].required = False
        self.fields["listed_value"].help_text = "Em branco: usa o valor anunciado do imóvel."
        if not is_admin:
            self.fields.pop("broker")
            if broker is not None:
                self.fields["property"].queryset = self.fields["property"].queryset.filter(broker=broker)
                self.fields["client"].queryset = self.fields["client"].queryset.filter(broker=broker)

    def clean_offered_value(self):
        value = self.cleaned_data["offered_value"]
        if value <= 0:
            raise forms.ValidationError("Informe um valor maior que zero.")
        return value


class CounterOfferForm(BootstrapFormMixin, forms.Form):
    side = forms.ChoiceField(label="Contraproposta de", choices=ProposalEvent.Side.choices[:2])
    value = forms.DecimalField(label="Novo valor (R$)", max_digits=14, decimal_places=2, min_value=1)
    note = forms.CharField(label="Condições / observação", required=False, widget=forms.Textarea(attrs={"rows": 2}))


class StatusForm(BootstrapFormMixin, forms.Form):
    status = forms.ChoiceField(label="Novo status", choices=Proposal.Status.choices)
    note = forms.CharField(label="Observação", required=False)


class DocumentForm(BootstrapFormMixin, forms.Form):
    file = forms.FileField(label="Arquivo", validators=[validate_document_file])
    description = forms.CharField(label="Descrição", max_length=140, required=False)

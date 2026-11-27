from django import forms

from apps.core.forms import BootstrapFormMixin, MultipleFileField
from apps.core.validators import validate_image_file

from .models import Feature, Owner, Property


class PropertyForm(BootstrapFormMixin, forms.ModelForm):
    new_photos = MultipleFileField(label="Adicionar fotografias",
                                   help_text="Selecione quantas fotos quiser (JPG, PNG ou WEBP). "
                                             "Elas são otimizadas automaticamente.")

    class Meta:
        model = Property
        fields = [
            "title", "property_type", "purpose", "price", "condo_fee", "iptu", "accepts_financing",
            "accepts_exchange", "zipcode", "address", "number", "complement", "neighborhood", "city", "state",
            "show_exact_address", "latitude", "longitude", "total_area", "built_area", "bedrooms", "suites",
            "bathrooms", "parking_spaces", "has_pool", "is_furnished", "description", "features", "video_url",
            "video_file", "virtual_tour_url", "broker", "owner", "status", "is_featured", "meta_title",
            "meta_description",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 7}),
            "features": forms.CheckboxSelectMultiple,
            "zipcode": forms.TextInput(attrs={"data-cep": "1", "inputmode": "numeric", "placeholder": "00000-000"}),
            "state": forms.TextInput(attrs={"maxlength": 2, "style": "text-transform:uppercase"}),
        }

    def __init__(self, *args, user=None, broker=None, is_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_admin = is_admin
        self.broker = broker
        self.fields["features"].queryset = Feature.objects.all()
        self.fields["broker"].queryset = self.fields["broker"].queryset.filter(is_active=True)
        self.fields["broker"].required = True
        if not is_admin:
            # Corretor: não escolhe corretor, não define destaque e não publica sem permissão.
            for name in ("broker", "is_featured"):
                self.fields.pop(name, None)
            allowed = [Property.Status.DRAFT, Property.Status.PENDING]
            if broker is not None and broker.can_publish_properties:
                allowed += [Property.Status.PUBLISHED, Property.Status.RESERVED, Property.Status.INACTIVE]
            if self.instance.pk and self.instance.status not in allowed:
                allowed.append(self.instance.status)
            self.fields["status"].choices = [c for c in Property.Status.choices if c[0] in allowed]
            self.fields["owner"].queryset = Owner.objects.filter(properties__broker=broker).distinct() \
                if broker is not None else Owner.objects.none()
            self.fields["owner"].help_text = "Proprietários dos seus imóveis. Novos proprietários: peça ao administrador."

    def clean_new_photos(self):
        files = self.cleaned_data.get("new_photos") or []
        for f in files:
            validate_image_file(f)
        return files

    def clean(self):
        data = super().clean()
        suites, bedrooms = data.get("suites") or 0, data.get("bedrooms") or 0
        if suites > bedrooms and data.get("property_type") not in ("terreno", "comercial", "sala", "galpao"):
            self.add_error("suites", "O número de suítes não pode ser maior que o de quartos.")
        built, total = data.get("built_area"), data.get("total_area")
        if built and total and built > total * 3:
            self.add_error("built_area", "Área construída muito acima da área total — confira os valores.")
        return data


class OwnerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Owner
        fields = ["name", "document", "phone", "whatsapp", "email", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}


class FeatureForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Feature
        fields = ["name", "icon"]


class PhotoCaptionForm(BootstrapFormMixin, forms.Form):
    caption = forms.CharField(max_length=140, required=False)

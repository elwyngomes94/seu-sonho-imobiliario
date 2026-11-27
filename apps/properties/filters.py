"""Busca inteligente de imóveis — usada pelo site e pela API."""
import django_filters
from django.db.models import Q

from .models import Feature, Property, PropertyType, Purpose

TRUE_VALUES = {"1", "on", "true", "sim", "yes"}

ORDERING_CHOICES = [
    ("recentes", "Mais recentes"),
    ("menor_preco", "Menor preço"),
    ("maior_preco", "Maior preço"),
    ("maior_area", "Maior área"),
]
ORDERING_MAP = {
    "recentes": ["-published_at", "-created_at"],
    "menor_preco": ["price"],
    "maior_preco": ["-price"],
    "maior_area": ["-total_area"],
}


class PropertyFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="filter_q", label="Palavra-chave ou código")
    tipo = django_filters.MultipleChoiceFilter(field_name="property_type", choices=PropertyType.choices,
                                               label="Tipo de imóvel")
    finalidade = django_filters.ChoiceFilter(field_name="purpose", choices=Purpose.choices, label="Finalidade")
    cidade = django_filters.CharFilter(field_name="city", lookup_expr="iexact", label="Cidade")
    bairro = django_filters.CharFilter(method="filter_bairro", label="Bairro")
    preco_min = django_filters.NumberFilter(field_name="price", lookup_expr="gte", label="Preço mínimo")
    preco_max = django_filters.NumberFilter(field_name="price", lookup_expr="lte", label="Preço máximo")
    quartos = django_filters.NumberFilter(field_name="bedrooms", lookup_expr="gte", label="Quartos (mín.)")
    banheiros = django_filters.NumberFilter(field_name="bathrooms", lookup_expr="gte", label="Banheiros (mín.)")
    vagas = django_filters.NumberFilter(field_name="parking_spaces", lookup_expr="gte", label="Vagas (mín.)")
    area_min = django_filters.NumberFilter(field_name="total_area", lookup_expr="gte", label="Área mínima")
    area_max = django_filters.NumberFilter(field_name="total_area", lookup_expr="lte", label="Área máxima")
    piscina = django_filters.CharFilter(method="filter_flag", label="Com piscina")
    mobiliado = django_filters.CharFilter(method="filter_flag", label="Mobiliado")
    suite = django_filters.CharFilter(method="filter_flag", label="Com suíte")
    caracteristicas = django_filters.ModelMultipleChoiceFilter(
        field_name="features__slug", to_field_name="slug", queryset=Feature.objects.all(), conjoined=True,
        label="Características",
    )
    corretor = django_filters.NumberFilter(field_name="broker_id", label="Corretor")
    ordenar = django_filters.ChoiceFilter(method="filter_ordering", choices=ORDERING_CHOICES, label="Ordenar por",
                                          empty_label=None)

    class Meta:
        model = Property
        fields: list[str] = []

    def filter_q(self, qs, name, value):
        value = value.strip()
        if not value:
            return qs
        return qs.filter(
            Q(code__iexact=value) | Q(title__icontains=value) | Q(description__icontains=value)
            | Q(neighborhood__icontains=value) | Q(city__icontains=value)
        )

    def filter_bairro(self, qs, name, value):
        bairros = [b.strip() for b in value.split(",") if b.strip()]
        if not bairros:
            return qs
        cond = Q()
        for b in bairros:
            cond |= Q(neighborhood__icontains=b)
        return qs.filter(cond)

    def filter_flag(self, qs, name, value):
        if str(value).lower() not in TRUE_VALUES:
            return qs
        if name == "piscina":
            return qs.filter(has_pool=True)
        if name == "mobiliado":
            return qs.filter(is_furnished=True)
        if name == "suite":
            return qs.filter(suites__gte=1)
        return qs

    def filter_ordering(self, qs, name, value):
        return qs.order_by(*ORDERING_MAP.get(value, ORDERING_MAP["recentes"]))

    @property
    def qs(self):
        qs = super().qs
        if "caracteristicas" in self.data:
            qs = qs.distinct()
        if not self.data.get("ordenar"):
            qs = qs.order_by(*ORDERING_MAP["recentes"])
        return qs

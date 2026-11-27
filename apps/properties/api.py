from rest_framework import serializers, viewsets
from rest_framework.permissions import AllowAny

from .filters import PropertyFilter
from .models import Feature, Property, PropertyPhoto


class FeatureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feature
        fields = ["id", "name", "slug", "icon"]


class PhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PropertyPhoto
        fields = ["id", "image", "thumbnail", "caption", "is_cover", "order"]


class PropertyListSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_property_type_display", read_only=True)
    purpose_display = serializers.CharField(source="get_purpose_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    cover = serializers.SerializerMethodField()
    url = serializers.CharField(source="absolute_url", read_only=True)

    class Meta:
        model = Property
        fields = ["id", "code", "slug", "title", "property_type", "type_display", "purpose", "purpose_display",
                  "status", "status_display", "price", "condo_fee", "neighborhood", "city", "state", "total_area",
                  "built_area", "bedrooms", "suites", "bathrooms", "parking_spaces", "has_pool", "is_furnished",
                  "is_featured", "cover", "url", "published_at"]

    def get_cover(self, obj):
        cover = obj.cover
        if not cover:
            return None
        request = self.context.get("request")
        url = cover.thumb_url
        return request.build_absolute_uri(url) if request else url


class PropertyDetailSerializer(PropertyListSerializer):
    photos = PhotoSerializer(many=True, read_only=True)
    features = FeatureSerializer(many=True, read_only=True)
    broker = serializers.SerializerMethodField()
    address = serializers.CharField(source="public_address", read_only=True)

    class Meta(PropertyListSerializer.Meta):
        fields = PropertyListSerializer.Meta.fields + [
            "description", "iptu", "accepts_financing", "accepts_exchange", "address", "video_url",
            "virtual_tour_url", "photos", "features", "broker",
        ]

    def get_broker(self, obj):
        b = obj.broker
        if not b:
            return None
        return {"id": b.pk, "name": b.full_name, "creci": b.creci, "whatsapp": b.whatsapp_number,
                "slug": b.slug}


class PropertyViewSet(viewsets.ReadOnlyModelViewSet):
    """Imóveis publicados. Filtros iguais aos do site (ex.: ?finalidade=venda&cidade=Campinas&quartos=3)."""

    permission_classes = [AllowAny]
    filterset_class = PropertyFilter
    lookup_field = "code"

    def get_queryset(self):
        return Property.objects.public().select_related("broker").prefetch_related("photos", "features")

    def get_serializer_class(self):
        return PropertyDetailSerializer if self.action == "retrieve" else PropertyListSerializer


class FeatureViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    queryset = Feature.objects.all()
    serializer_class = FeatureSerializer
    pagination_class = None

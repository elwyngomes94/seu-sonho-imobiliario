from rest_framework import mixins, permissions, serializers, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser

from apps.core.validators import validate_image_file
from apps.properties.models import Feature, Property

from . import services
from .matching import matching_properties
from .models import BuyIntent, ContactRequest, SellRequest


class _PublicCreate(mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [permissions.AllowAny]
    throttle_scope = "public_forms"


class ConsentMixin(serializers.Serializer):
    consent = serializers.BooleanField(write_only=True)

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("É necessário aceitar a Política de Privacidade.")
        return value


class ContactSerializer(ConsentMixin, serializers.ModelSerializer):
    property_code = serializers.SlugRelatedField(slug_field="code", source="property", required=False,
                                                 allow_null=True, queryset=Property.objects.public())

    class Meta:
        model = ContactRequest
        fields = ["id", "name", "email", "phone", "message", "property_code", "consent"]

    def create(self, validated_data):
        validated_data.pop("consent")
        return services.register_contact(user=self.context["request"].user, **validated_data)


class ContactRequestViewSet(_PublicCreate):
    serializer_class = ContactSerializer


class SellSerializer(ConsentMixin, serializers.ModelSerializer):
    photos = serializers.ListField(child=serializers.ImageField(validators=[validate_image_file]), required=False,
                                   write_only=True, max_length=20)

    class Meta:
        model = SellRequest
        fields = ["id", "protocol", "name", "phone", "whatsapp", "email", "property_type", "purpose", "address",
                  "city", "state", "neighborhood", "zipcode", "desired_price", "area", "bedrooms", "bathrooms",
                  "parking_spaces", "description", "photos", "consent", "status"]
        read_only_fields = ["id", "protocol", "status"]

    def create(self, validated_data):
        validated_data.pop("consent")
        photos = validated_data.pop("photos", [])
        return services.create_sell_request(validated_data, photos, self.context["request"].user)


class SellRequestViewSet(_PublicCreate):
    serializer_class = SellSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]


class BuySerializer(ConsentMixin, serializers.ModelSerializer):
    features = serializers.SlugRelatedField(slug_field="slug", many=True, required=False,
                                            queryset=Feature.objects.all())

    class Meta:
        model = BuyIntent
        fields = ["id", "protocol", "name", "phone", "whatsapp", "email", "purpose", "city", "neighborhoods",
                  "property_type", "min_price", "max_price", "bedrooms", "parking_spaces", "features", "wants_pool",
                  "notes", "timeframe", "consent"]
        read_only_fields = ["id", "protocol"]

    def create(self, validated_data):
        validated_data.pop("consent")
        features = validated_data.pop("features", [])
        return services.create_buy_intent(validated_data, features, self.context["request"].user)


class BuyIntentViewSet(_PublicCreate):
    serializer_class = BuySerializer

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        intent = BuyIntent.objects.get(pk=response.data["id"])
        response.data["imoveis_compativeis"] = [
            {"code": m.property.code, "title": m.property.title, "price": m.property.price, "score": m.score,
             "url": m.property.absolute_url} for m in matching_properties(intent, limit=6)
        ]
        return response

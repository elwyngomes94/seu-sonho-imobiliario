from rest_framework import mixins, permissions, serializers, viewsets

from apps.properties.api import PropertyListSerializer
from apps.properties.models import Property

from .models import Favorite


class FavoriteSerializer(serializers.ModelSerializer):
    property = PropertyListSerializer(read_only=True)
    property_code = serializers.SlugRelatedField(slug_field="code", source="property", write_only=True,
                                                 queryset=Property.objects.public())

    class Meta:
        model = Favorite
        fields = ["id", "property", "property_code", "created_at"]

    def validate(self, attrs):
        user = self.context["request"].user
        if Favorite.objects.filter(user=user, property=attrs["property"]).exists():
            raise serializers.ValidationError("Imóvel já está nos favoritos.")
        return attrs


class FavoriteViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin,
                      viewsets.GenericViewSet):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = FavoriteSerializer

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user).select_related("property").prefetch_related(
            "property__photos")

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

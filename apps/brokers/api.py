from rest_framework import serializers, viewsets
from rest_framework.permissions import AllowAny

from .models import Broker


class BrokerSerializer(serializers.ModelSerializer):
    specialties = serializers.ListField(source="specialties_list", read_only=True)
    url = serializers.CharField(source="get_absolute_url", read_only=True)

    class Meta:
        model = Broker
        fields = ["id", "full_name", "slug", "photo", "creci", "phone", "whatsapp", "email", "bio", "specialties",
                  "region", "url"]


class BrokerViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = BrokerSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return Broker.objects.active().filter(show_on_website=True)

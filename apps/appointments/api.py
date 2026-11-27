from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.utils.dateparse import parse_date
from rest_framework import mixins, permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.core.permissions import get_broker, is_admin
from apps.properties.models import Property

from . import services
from .models import Appointment


class AppointmentSerializer(serializers.ModelSerializer):
    property_code = serializers.SlugRelatedField(slug_field="code", source="property",
                                                 queryset=Property.objects.public())
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    broker_name = serializers.SerializerMethodField()
    consent = serializers.BooleanField(write_only=True)

    class Meta:
        model = Appointment
        fields = ["id", "property_code", "name", "phone", "email", "date", "time", "notes", "status",
                  "status_display", "broker_name", "consent", "created_at"]
        read_only_fields = ["id", "status", "created_at"]

    def get_broker_name(self, obj):
        return obj.broker.full_name if obj.broker_id else None

    def validate_consent(self, value):
        if not value:
            raise serializers.ValidationError("É necessário aceitar a Política de Privacidade.")
        return value

    def create(self, validated_data):
        validated_data.pop("consent", None)
        request = self.context["request"]
        try:
            return services.create_appointment(user=request.user, source="site", **validated_data)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"non_field_errors": exc.messages}) from exc


class AppointmentViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin,
                         viewsets.GenericViewSet):
    """Criação pública de solicitações de visita; listagem para usuários autenticados."""

    serializer_class = AppointmentSerializer

    def get_permissions(self):
        if self.action in ("create", "slots"):
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_throttles(self):
        if self.action == "create":
            self.throttle_scope = "public_forms"
        return super().get_throttles()

    def get_queryset(self):
        user = self.request.user
        qs = Appointment.objects.select_related("property", "broker")
        if is_admin(user):
            return qs
        broker = get_broker(user)
        if broker is not None:
            return qs.filter(broker=broker)
        return qs.filter(Q(email__iexact=user.email) | Q(client__user=user))

    @action(detail=False, methods=["get"], url_path="horarios")
    def slots(self, request):
        """GET /api/v1/visitas/horarios/?imovel=SSI00001&data=2026-12-01"""
        prop = Property.objects.public().filter(code=request.query_params.get("imovel", "")).first()
        date = parse_date(request.query_params.get("data", "") or "")
        if prop is None or date is None:
            return Response({"detail": "Informe imovel (código) e data (AAAA-MM-DD)."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response({"imovel": prop.code, "data": date, "horarios": services.available_slots(prop.broker, date)})

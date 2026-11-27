from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import get_broker, is_admin

from .models import User


class MeSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name", "full_name", "role", "phone", "whatsapp"]
        read_only_fields = ["id", "email", "role"]


class MeView(APIView):
    """Dados do usuário autenticado (útil para o app móvel)."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        data = MeSerializer(request.user).data
        broker = get_broker(request.user)
        data["is_admin"] = is_admin(request.user)
        data["broker_id"] = broker.pk if broker else None
        return Response(data)

    def patch(self, request):
        serializer = MeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

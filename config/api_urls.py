"""API REST v1 — preparada para o site, o painel e futuros aplicativos móveis."""
from django.urls import include, path
from rest_framework.authtoken.views import obtain_auth_token
from rest_framework.routers import DefaultRouter

from apps.accounts.api import MeView
from apps.appointments.api import AppointmentViewSet
from apps.brokers.api import BrokerViewSet
from apps.clients.api import FavoriteViewSet
from apps.leads.api import BuyIntentViewSet, ContactRequestViewSet, SellRequestViewSet
from apps.notifications.api import NotificationViewSet
from apps.properties.api import FeatureViewSet, PropertyViewSet

router = DefaultRouter()
router.register("imoveis", PropertyViewSet, basename="api-property")
router.register("caracteristicas", FeatureViewSet, basename="api-feature")
router.register("corretores", BrokerViewSet, basename="api-broker")
router.register("visitas", AppointmentViewSet, basename="api-appointment")
router.register("favoritos", FavoriteViewSet, basename="api-favorite")
router.register("contato", ContactRequestViewSet, basename="api-contact")
router.register("quero-vender", SellRequestViewSet, basename="api-sell")
router.register("quero-comprar", BuyIntentViewSet, basename="api-buy")
router.register("notificacoes", NotificationViewSet, basename="api-notification")

urlpatterns = [
    path("auth/token/", obtain_auth_token, name="api-token"),
    path("me/", MeView.as_view(), name="api-me"),
    path("", include(router.urls)),
]

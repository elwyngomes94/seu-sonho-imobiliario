"""Rotas do painel administrativo (administradores e corretores)."""
from django.urls import include, path

urlpatterns = [
    path("", include("apps.reports.panel_urls")),
    path("imoveis/", include("apps.properties.panel_urls")),
    path("corretores/", include("apps.brokers.panel_urls")),
    path("clientes/", include("apps.clients.panel_urls")),
    path("visitas/", include("apps.appointments.panel_urls")),
    path("captacao/", include("apps.leads.panel_urls")),
    path("crm/", include("apps.crm.panel_urls")),
    path("propostas/", include("apps.proposals.panel_urls")),
    path("notificacoes/", include("apps.notifications.panel_urls")),
    path("sistema/", include("apps.core.panel_urls")),
    path("usuarios/", include("apps.accounts.panel_urls")),
]

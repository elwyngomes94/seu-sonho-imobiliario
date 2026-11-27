from django.urls import path

from . import views

app_name = "clients"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("favoritos/", views.favorites, name="favorites"),
    path("favoritos/<str:code>/alternar/", views.toggle_favorite, name="toggle_favorite"),
    path("visitas/", views.appointments, name="appointments"),
    path("visitas/<int:pk>/cancelar/", views.cancel_appointment, name="cancel_appointment"),
    path("solicitacoes/", views.requests_view, name="requests"),
    path("historico/", views.history, name="history"),
    path("dados/", views.profile, name="profile"),
    path("privacidade/", views.privacy, name="privacy"),
    path("privacidade/exportar/", views.export_data, name="export_data"),
]

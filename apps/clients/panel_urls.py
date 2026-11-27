from django.urls import path

from . import panel_views as v

app_name = "panel_clients"

urlpatterns = [
    path("", v.ClientListView.as_view(), name="list"),
    path("novo/", v.ClientCreateView.as_view(), name="create"),
    path("<int:pk>/", v.ClientDetailView.as_view(), name="detail"),
    path("<int:pk>/editar/", v.ClientUpdateView.as_view(), name="edit"),
]

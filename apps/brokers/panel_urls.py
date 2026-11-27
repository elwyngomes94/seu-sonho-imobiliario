from django.urls import path

from . import panel_views as v

app_name = "panel_brokers"

urlpatterns = [
    path("", v.BrokerListView.as_view(), name="list"),
    path("novo/", v.BrokerCreateView.as_view(), name="create"),
    path("meu-perfil/", v.MyProfileView.as_view(), name="my_profile"),
    path("indisponibilidades/", v.TimeOffListView.as_view(), name="timeoff"),
    path("indisponibilidades/nova/", v.TimeOffCreateView.as_view(), name="timeoff_create"),
    path("indisponibilidades/<int:pk>/excluir/", v.TimeOffDeleteView.as_view(), name="timeoff_delete"),
    path("<int:pk>/", v.BrokerDetailView.as_view(), name="detail"),
    path("<int:pk>/editar/", v.BrokerUpdateView.as_view(), name="edit"),
]

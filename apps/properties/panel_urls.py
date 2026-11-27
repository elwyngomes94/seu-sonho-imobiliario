from django.urls import path

from apps.videos.panel_views import GenerateVideoView

from . import panel_views as v

app_name = "panel_properties"

urlpatterns = [
    path("", v.PropertyListView.as_view(), name="list"),
    path("novo/", v.PropertyCreateView.as_view(), name="create"),
    path("<int:pk>/", v.PropertyDetailView.as_view(), name="detail"),
    path("<int:pk>/editar/", v.PropertyUpdateView.as_view(), name="edit"),
    path("<int:pk>/excluir/", v.PropertyDeleteView.as_view(), name="delete"),
    path("<int:pk>/status/", v.PropertyStatusView.as_view(), name="status"),
    path("<int:pk>/video/", GenerateVideoView.as_view(), name="generate_video"),
    path("<int:pk>/destaque/", v.PropertyFeatureToggleView.as_view(), name="toggle_featured"),
    path("fotos/<int:pk>/<str:action>/", v.PhotoActionView.as_view(), name="photo_action"),
    path("proprietarios/", v.OwnerListView.as_view(), name="owners"),
    path("proprietarios/novo/", v.OwnerCreateView.as_view(), name="owner_create"),
    path("proprietarios/<int:pk>/editar/", v.OwnerUpdateView.as_view(), name="owner_edit"),
    path("proprietarios/<int:pk>/excluir/", v.OwnerDeleteView.as_view(), name="owner_delete"),
    path("caracteristicas/", v.FeatureListView.as_view(), name="features"),
    path("caracteristicas/nova/", v.FeatureCreateView.as_view(), name="feature_create"),
    path("caracteristicas/<int:pk>/editar/", v.FeatureUpdateView.as_view(), name="feature_edit"),
    path("caracteristicas/<int:pk>/excluir/", v.FeatureDeleteView.as_view(), name="feature_delete"),
]

from django.urls import path

from . import panel_views as v

app_name = "panel_core"

urlpatterns = [
    path("configuracoes/", v.SiteSettingsView.as_view(), name="settings"),
    path("depoimentos/", v.TestimonialListView.as_view(), name="testimonials"),
    path("depoimentos/novo/", v.TestimonialCreateView.as_view(), name="testimonial_create"),
    path("depoimentos/<int:pk>/editar/", v.TestimonialUpdateView.as_view(), name="testimonial_edit"),
    path("depoimentos/<int:pk>/excluir/", v.TestimonialDeleteView.as_view(), name="testimonial_delete"),
    path("auditoria/", v.ActivityLogListView.as_view(), name="activity_log"),
]

from django.urls import path

from . import panel_views as v

app_name = "panel_crm"

urlpatterns = [
    path("", v.PipelineView.as_view(), name="pipeline"),
    path("nova/", v.OpportunityCreateView.as_view(), name="create"),
    path("<int:pk>/", v.OpportunityDetailView.as_view(), name="detail"),
    path("<int:pk>/editar/", v.OpportunityUpdateView.as_view(), name="edit"),
    path("<int:pk>/etapa/", v.MoveStageView.as_view(), name="move"),
    path("<int:pk>/atendimento/", v.AddInteractionView.as_view(), name="add_interaction"),
]

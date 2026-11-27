from django.urls import path

from . import panel_views as v

app_name = "panel_proposals"

urlpatterns = [
    path("", v.ProposalListView.as_view(), name="list"),
    path("nova/", v.ProposalCreateView.as_view(), name="create"),
    path("documentos/<int:pk>/", v.DocumentDownloadView.as_view(), name="document"),
    path("<int:pk>/", v.ProposalDetailView.as_view(), name="detail"),
    path("<int:pk>/<str:action>/", v.ProposalActionView.as_view(), name="action"),
]

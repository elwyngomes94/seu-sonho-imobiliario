from django.urls import path

from . import panel_views as v

app_name = "panel_reports"

urlpatterns = [
    path("", v.DashboardView.as_view(), name="dashboard"),
    path("dashboard/dados/", v.DashboardDataView.as_view(), name="dashboard_data"),
    path("relatorios/", v.ReportsView.as_view(), name="reports"),
    path("relatorios/exportar/<str:kind>/", v.ExportCSVView.as_view(), name="export"),
]

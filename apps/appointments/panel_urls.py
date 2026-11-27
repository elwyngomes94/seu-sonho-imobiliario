from django.urls import path

from . import panel_views as v

app_name = "panel_appointments"

urlpatterns = [
    path("", v.CalendarView.as_view(), name="calendar"),
    path("eventos/", v.CalendarEventsView.as_view(), name="events"),
    path("lista/", v.AppointmentListView.as_view(), name="list"),
    path("nova/", v.AppointmentCreateView.as_view(), name="create"),
    path("horarios/", v.SlotsView.as_view(), name="slots"),
    path("<int:pk>/", v.AppointmentDetailView.as_view(), name="detail"),
    path("<int:pk>/<str:action>/", v.AppointmentActionView.as_view(), name="action"),
]

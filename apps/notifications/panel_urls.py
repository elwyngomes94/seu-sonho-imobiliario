from django.urls import path

from . import panel_views as v

app_name = "panel_notifications"

urlpatterns = [
    path("", v.NotificationListView.as_view(), name="list"),
    path("<int:pk>/abrir/", v.open_notification, name="open"),
    path("marcar-lidas/", v.mark_all_read, name="mark_all_read"),
    path("feed/", v.unread_feed, name="feed"),
    path("enviadas/", v.OutboundMessageListView.as_view(), name="outbound"),
]

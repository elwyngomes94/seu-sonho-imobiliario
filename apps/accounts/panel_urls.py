from django.urls import path

from . import panel_views as v

app_name = "panel_accounts"

urlpatterns = [
    path("", v.UserListView.as_view(), name="users"),
    path("novo/", v.UserCreateView.as_view(), name="user_create"),
    path("<int:pk>/editar/", v.UserUpdateView.as_view(), name="user_edit"),
    path("lgpd/", v.DeletionRequestListView.as_view(), name="deletion_requests"),
    path("lgpd/<int:pk>/", v.deletion_detail, name="deletion_detail"),
]

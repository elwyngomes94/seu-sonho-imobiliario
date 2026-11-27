from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("entrar/", views.LoginView.as_view(), name="login"),
    path("sair/", views.LogoutView.as_view(), name="logout"),
    path("cadastro/", views.signup, name="signup"),
    path("redirecionar/", views.redirect_after_login, name="redirect"),
    path("senha/alterar/", views.PasswordChangeView.as_view(), name="password_change"),
    path("senha/recuperar/", views.PasswordResetView.as_view(), name="password_reset"),
    path("senha/recuperar/enviado/", views.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("senha/redefinir/<uidb64>/<token>/", views.PasswordResetConfirmView.as_view(),
         name="password_reset_confirm"),
    path("senha/redefinida/", views.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]

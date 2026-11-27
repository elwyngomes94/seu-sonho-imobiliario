from django.urls import path

from . import views

app_name = "website"

urlpatterns = [
    path("", views.home, name="home"),
    path("imoveis/", views.search, name="search"),
    path("imovel/<slug:slug>/", views.property_detail, name="property_detail"),
    path("i/<str:code>/", views.property_short, name="property_short"),
    path("i/<str:code>/qrcode.png", views.property_qr, name="property_qr"),
    path("i/<str:code>/agendar-visita/", views.schedule_visit, name="schedule_visit"),
    path("i/<str:code>/visita-solicitada/", views.visit_success, name="visit_success"),
    path("i/<str:code>/horarios/", views.visit_slots, name="visit_slots"),
    path("comparar/", views.compare, name="compare"),
    path("comparar/limpar/", views.compare_clear, name="compare_clear"),
    path("comparar/<str:code>/", views.compare_toggle, name="compare_toggle"),
    path("corretores/", views.brokers, name="brokers"),
    path("corretores/<slug:slug>/", views.broker_detail, name="broker_detail"),
    path("sobre/", views.about, name="about"),
    path("contato/", views.contact, name="contact"),
    path("quero-vender-meu-imovel/", views.sell, name="sell"),
    path("quero-vender-meu-imovel/recebido/<str:protocol>/", views.sell_success, name="sell_success"),
    path("quero-comprar-meu-imovel/", views.buy, name="buy"),
    path("quero-comprar-meu-imovel/recebido/<str:protocol>/", views.buy_success, name="buy_success"),
    path("politica-de-privacidade/", views.privacy, name="privacy"),
    path("termos-de-uso/", views.terms, name="terms"),
    path("privacidade/solicitar-exclusao/", views.data_request, name="data_request"),
]

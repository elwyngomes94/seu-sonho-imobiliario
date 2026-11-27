from django.urls import path

from . import panel_views as v

app_name = "panel_leads"

urlpatterns = [
    path("contatos/", v.ContactListView.as_view(), name="contacts"),
    path("contatos/<int:pk>/atendido/", v.ContactHandledView.as_view(), name="contact_handled"),
    path("quero-vender/", v.SellListView.as_view(), name="sell_list"),
    path("quero-vender/<int:pk>/", v.SellDetailView.as_view(), name="sell_detail"),
    path("quero-vender/<int:pk>/atualizar/", v.SellUpdateView.as_view(), name="sell_update"),
    path("quero-vender/<int:pk>/converter/", v.SellConvertView.as_view(), name="sell_convert"),
    path("quero-comprar/", v.BuyListView.as_view(), name="buy_list"),
    path("quero-comprar/<int:pk>/", v.BuyDetailView.as_view(), name="buy_detail"),
    path("quero-comprar/<int:pk>/editar/", v.BuyUpdateView.as_view(), name="buy_edit"),
    path("quero-comprar/<int:pk>/contato/<int:property_pk>/", v.MatchContactedView.as_view(),
         name="match_contacted"),
]

from django.contrib import admin

from .models import Client, Favorite


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "interest_type", "source", "broker", "created_at")
    list_filter = ("interest_type", "source", "broker", "is_anonymized")
    search_fields = ("name", "email", "phone", "whatsapp")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "property", "created_at")

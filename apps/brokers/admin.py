from django.contrib import admin

from .models import Broker, BrokerTimeOff


@admin.register(Broker)
class BrokerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "creci", "phone", "email", "is_active", "show_on_website")
    list_filter = ("is_active", "show_on_website")
    search_fields = ("full_name", "creci", "email")
    prepopulated_fields = {"slug": ("full_name",)}


@admin.register(BrokerTimeOff)
class BrokerTimeOffAdmin(admin.ModelAdmin):
    list_display = ("broker", "start", "end", "reason")

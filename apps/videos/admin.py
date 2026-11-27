from django.contrib import admin

from .models import PropertyVideo


@admin.register(PropertyVideo)
class PropertyVideoAdmin(admin.ModelAdmin):
    list_display = ("property", "status", "duration", "photos_used", "ai_captions", "updated_at")
    list_filter = ("status", "ai_captions")

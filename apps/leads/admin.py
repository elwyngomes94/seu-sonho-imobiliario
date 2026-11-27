from django.contrib import admin

from .models import BuyIntent, ContactRequest, PropertyMatch, SellRequest, SellRequestEvent, SellRequestPhoto


class SellPhotoInline(admin.TabularInline):
    model = SellRequestPhoto
    extra = 0


class SellEventInline(admin.TabularInline):
    model = SellRequestEvent
    extra = 0
    readonly_fields = ("status", "note", "user", "created_at")


@admin.register(SellRequest)
class SellRequestAdmin(admin.ModelAdmin):
    list_display = ("protocol", "name", "property_type", "purpose", "city", "status", "broker", "created_at")
    list_filter = ("status", "purpose", "property_type")
    search_fields = ("protocol", "name", "email", "neighborhood")
    inlines = [SellPhotoInline, SellEventInline]


@admin.register(BuyIntent)
class BuyIntentAdmin(admin.ModelAdmin):
    list_display = ("protocol", "name", "city", "property_type", "max_price", "is_active", "broker")
    list_filter = ("is_active", "purpose", "property_type")
    search_fields = ("protocol", "name", "email", "city")


@admin.register(ContactRequest)
class ContactRequestAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "property", "handled", "created_at")
    list_filter = ("kind", "handled")


@admin.register(PropertyMatch)
class PropertyMatchAdmin(admin.ModelAdmin):
    list_display = ("intent", "property", "score", "contacted", "created_at")

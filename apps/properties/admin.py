from django.contrib import admin

from .models import Feature, Owner, Property, PropertyPhoto


class PhotoInline(admin.TabularInline):
    model = PropertyPhoto
    extra = 1
    fields = ("image", "caption", "order", "is_cover")


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "property_type", "purpose", "price", "city", "status", "is_featured", "broker")
    list_filter = ("status", "purpose", "property_type", "is_featured", "city")
    search_fields = ("code", "title", "neighborhood", "city")
    filter_horizontal = ("features",)
    inlines = [PhotoInline]
    readonly_fields = ("code", "slug", "views_count", "published_at")


@admin.register(Feature)
class FeatureAdmin(admin.ModelAdmin):
    list_display = ("name", "icon")


@admin.register(Owner)
class OwnerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email")
    search_fields = ("name", "document", "email")

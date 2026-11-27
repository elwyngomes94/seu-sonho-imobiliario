from django.contrib import admin

from .models import Interaction, Opportunity


class InteractionInline(admin.TabularInline):
    model = Interaction
    extra = 0
    fields = ("kind", "description", "created_by", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ("__str__", "client", "broker", "stage", "expected_value", "updated_at")
    list_filter = ("stage", "broker")
    search_fields = ("client__name", "title")
    inlines = [InteractionInline]


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ("client", "kind", "broker", "created_at")
    list_filter = ("kind",)

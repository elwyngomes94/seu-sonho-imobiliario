from django.contrib import admin

from .models import Proposal, ProposalDocument, ProposalEvent


class DocInline(admin.TabularInline):
    model = ProposalDocument
    extra = 0


class EventInline(admin.TabularInline):
    model = ProposalEvent
    extra = 0


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = ("code", "property", "client", "broker", "offered_value", "current_value", "status")
    list_filter = ("status", "kind")
    search_fields = ("code", "property__code", "client__name")
    inlines = [DocInline, EventInline]

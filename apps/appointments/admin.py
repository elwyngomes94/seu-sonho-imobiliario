from django.contrib import admin

from .models import Appointment, AppointmentEvent


class EventInline(admin.TabularInline):
    model = AppointmentEvent
    extra = 0
    readonly_fields = ("status", "note", "user", "created_at")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("date", "time", "property", "name", "broker", "status")
    list_filter = ("status", "broker", "date")
    search_fields = ("name", "email", "phone", "property__code")
    inlines = [EventInline]

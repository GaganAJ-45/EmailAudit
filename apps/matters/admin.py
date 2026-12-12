from django.contrib import admin
from .models import Matter


@admin.register(Matter)
class MatterAdmin(admin.ModelAdmin):
    list_display = ("matter_reference", "client", "service_type", "financial_year", "status")
    search_fields = ("matter_reference", "client__client_name", "service_type")
    list_filter = ("status", "service_type", "financial_year")
    ordering = ("matter_reference",)
    readonly_fields = ("created_at", "updated_at")

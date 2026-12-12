from django.contrib import admin
from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("client_code", "client_name", "email", "status", "created_at")
    search_fields = ("client_code", "client_name", "email")
    list_filter = ("status",)
    ordering = ("client_name",)
    readonly_fields = ("created_at", "updated_at")

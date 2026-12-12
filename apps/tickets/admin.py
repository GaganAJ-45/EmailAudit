from django.contrib import admin
from .models import Ticket


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("ticket_number", "title", "client", "category", "priority", "status", "assigned_employee", "due_date")
    search_fields = ("ticket_number", "title", "client__client_name", "matter__matter_reference")
    list_filter = ("category", "priority", "status", "due_date")
    ordering = ("-created_at",)
    readonly_fields = ("ticket_number", "created_at", "updated_at", "closed_at")

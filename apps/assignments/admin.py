from django.contrib import admin
from .models import Assignment


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = ("ticket", "employee", "assigned_by", "assigned_at", "status")
    search_fields = ("ticket__ticket_number", "employee__employee_name")
    list_filter = ("status", "assigned_at")
    ordering = ("-assigned_at",)
    readonly_fields = ("assigned_at",)

from django.contrib import admin
from .models import Approval


@admin.register(Approval)
class ApprovalAdmin(admin.ModelAdmin):
    list_display = ("ticket", "approval_type", "approval_status", "requested_by", "approved_by", "requested_at", "reviewed_at")
    search_fields = ("ticket__ticket_number", "approval_type", "comments")
    list_filter = ("approval_status", "approval_type", "requested_at")
    ordering = ("-requested_at",)
    readonly_fields = ("requested_at",)

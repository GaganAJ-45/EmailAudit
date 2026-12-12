from django.contrib import admin
from .models import Email


@admin.register(Email)
class EmailAdmin(admin.ModelAdmin):
    list_display = ("subject", "sender", "received_at", "ai_status", "processing_status", "client", "matter")
    search_fields = ("external_message_id", "content_fingerprint", "thread_id", "sender", "recipient", "cc", "subject")
    list_filter = ("ai_status", "processing_status", "received_at")
    ordering = ("-received_at",)
    readonly_fields = ("created_at", "updated_at")

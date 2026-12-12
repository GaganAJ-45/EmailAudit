from django.contrib import admin
from .models import Attachment


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ("original_filename", "email", "content_type", "file_size", "processing_status", "created_at")
    search_fields = ("original_filename", "file_path", "email__subject")
    list_filter = ("processing_status", "content_type")
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)

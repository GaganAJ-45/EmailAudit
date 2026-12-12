from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "user", "action", "entity_type", "entity_id")
    search_fields = ("user__username", "action", "entity_type", "entity_id", "description")
    list_filter = ("action", "entity_type", "timestamp")
    ordering = ("-timestamp",)
    readonly_fields = ("user", "action", "entity_type", "entity_id", "description", "timestamp")
    def has_add_permission(self, request):
        return False

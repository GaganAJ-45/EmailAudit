from django.contrib import admin
from .models import Employee


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "employee_name", "email", "department", "role", "is_active")
    search_fields = ("employee_code", "employee_name", "email", "department")
    list_filter = ("department", "role", "is_active")
    ordering = ("employee_name",)
    readonly_fields = ("created_at", "updated_at")

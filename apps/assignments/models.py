from django.conf import settings
from django.db import models


class Assignment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "Active", "Active"
        COMPLETED = "Completed", "Completed"
        CANCELLED = "Cancelled", "Cancelled"

    ticket = models.ForeignKey("tickets.Ticket", on_delete=models.PROTECT, related_name="assignments")
    employee = models.ForeignKey("employees.Employee", on_delete=models.PROTECT, related_name="assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="ticket_assignments_made")
    assigned_at = models.DateTimeField(auto_now_add=True)
    assignment_reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["-assigned_at"]

    def __str__(self):
        return f"{self.ticket.ticket_number} → {self.employee.employee_name}"

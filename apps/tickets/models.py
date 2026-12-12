import uuid
from django.db import models
from django.utils import timezone


class Ticket(models.Model):
    class Category(models.TextChoices):
        TECHNICAL_SUPPORT = "Technical Support", "Technical Support"
        BILLING = "Billing", "Billing"
        COMPLAINT = "Complaint", "Complaint"
        GENERAL_ENQUIRY = "General Enquiry", "General Enquiry"
        OTHER = "Other", "Other"
        ACCOUNTING = "Accounting", "Accounting"
        CLIENT_DOCUMENTS = "Client Documents", "Client Documents"
        INCOME_TAX = "Income Tax", "Income Tax"
        GST = "GST", "GST"
        TDS = "TDS", "TDS"
        AUDIT = "Audit", "Audit"
        ROC = "ROC", "ROC"
        LITIGATION = "Litigation", "Litigation"
        FINANCE = "Finance", "Finance"
        INTERNAL = "Internal/Management", "Internal/Management"

    class Status(models.TextChoices):
        RECEIVED = "Received", "Received"
        AI_PROCESSING = "AI Processing", "AI Processing"
        NEEDS_CLARIFICATION = "Needs Clarification", "Needs Clarification"
        AWAITING_APPROVAL = "Awaiting Approval", "Awaiting Approval"
        ASSIGNED = "Assigned", "Assigned"
        IN_PROGRESS = "In Progress", "In Progress"
        AWAITING_CLIENT = "Awaiting Client", "Awaiting Client"
        AWAITING_INTERNAL = "Awaiting Internal Input", "Awaiting Internal Input"
        READY_FOR_REVIEW = "Ready for Review", "Ready for Review"
        REWORK = "Rework", "Rework"
        COMPLETED_PENDING_VERIFICATION = "Completed Pending Verification", "Completed Pending Verification"
        CLOSED = "Closed", "Closed"
        REOPENED = "Reopened", "Reopened"
        REJECTED = "Rejected/No Action", "Rejected/No Action"

    class Priority(models.TextChoices):
        LOW = "Low", "Low"
        NORMAL = "Normal", "Normal"
        HIGH = "High", "High"
        URGENT = "Urgent", "Urgent"

    ticket_number = models.CharField(max_length=32, unique=True, blank=True)
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True)
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.PROTECT, related_name="tickets")
    matter = models.ForeignKey("matters.Matter", null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    source_email = models.OneToOneField("emails.Email", null=True, blank=True, on_delete=models.SET_NULL, related_name="ticket")
    category = models.CharField(max_length=40, choices=Category.choices, default=Category.ACCOUNTING)
    ticket_type = models.CharField(max_length=100, blank=True)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    status = models.CharField(max_length=40, choices=Status.choices, default=Status.RECEIVED)
    assigned_employee = models.ForeignKey("employees.Employee", null=True, blank=True, on_delete=models.SET_NULL, related_name="current_tickets")
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            self.ticket_number = f"TKT-{timezone.now():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket_number} · {self.title}"

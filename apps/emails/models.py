from django.db import models


class Email(models.Model):
    class ProcessingStatus(models.TextChoices):
        RECEIVED = "Received", "Received"
        PROCESSING = "Processing", "Processing"
        PROCESSED = "Processed", "Processed"
        FAILED = "Failed", "Failed"

    class AIStatus(models.TextChoices):
        PENDING = "Pending", "Pending"
        PROCESSING = "Processing", "Processing"
        PROCESSED = "Processed", "Processed"
        FAILED = "Failed", "Failed"

    class TicketGenerationStatus(models.TextChoices):
        PENDING = "Pending", "Pending"
        PROCESSING = "Processing", "Processing"
        GENERATED = "Generated", "Generated"
        FAILED = "Failed", "Failed"

    class AICategory(models.TextChoices):
        TECHNICAL_SUPPORT = "Technical Support", "Technical Support"
        BILLING = "Billing", "Billing"
        COMPLAINT = "Complaint", "Complaint"
        GENERAL_ENQUIRY = "General Enquiry", "General Enquiry"
        OTHER = "Other", "Other"

    class AIPriority(models.TextChoices):
        CRITICAL = "Critical", "Critical"
        HIGH = "High", "High"
        MEDIUM = "Medium", "Medium"
        LOW = "Low", "Low"

    class AISentiment(models.TextChoices):
        POSITIVE = "Positive", "Positive"
        NEUTRAL = "Neutral", "Neutral"
        NEGATIVE = "Negative", "Negative"

    external_message_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    content_fingerprint = models.CharField(max_length=64, unique=True, null=True, blank=True)
    thread_id = models.CharField(max_length=255, blank=True)
    sender = models.EmailField(blank=True)
    recipient = models.TextField(blank=True, help_text="One or more recipient addresses")
    cc = models.TextField(blank=True, help_text="One or more CC addresses")
    subject = models.CharField(max_length=998, blank=True)
    body = models.TextField(blank=True)
    received_at = models.DateTimeField()
    processing_status = models.CharField(max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.RECEIVED)
    ai_status = models.CharField(max_length=20, choices=AIStatus.choices, default=AIStatus.PENDING)
    ai_category = models.CharField(max_length=40, choices=AICategory.choices, blank=True)
    ai_priority = models.CharField(max_length=10, choices=AIPriority.choices, blank=True)
    ai_summary = models.TextField(blank=True)
    ai_issue_description = models.TextField(blank=True)
    ai_client_name = models.CharField(max_length=255, null=True, blank=True)
    ai_matter_reference = models.CharField(max_length=255, null=True, blank=True)
    ai_action_items = models.JSONField(default=list, blank=True)
    ai_deadline = models.CharField(max_length=255, null=True, blank=True)
    ai_sentiment = models.CharField(max_length=10, choices=AISentiment.choices, blank=True)
    ai_confidence = models.FloatField(null=True, blank=True)
    ai_model_name = models.CharField(max_length=120, blank=True)
    ai_analyzed_at = models.DateTimeField(null=True, blank=True)
    ai_error = models.TextField(blank=True)
    ticket_generation_status = models.CharField(max_length=20, choices=TicketGenerationStatus.choices, default=TicketGenerationStatus.PENDING)
    ticket_generation_error = models.TextField(blank=True)
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.SET_NULL, related_name="emails")
    matter = models.ForeignKey("matters.Matter", null=True, blank=True, on_delete=models.SET_NULL, related_name="emails")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return self.subject or f"Email {self.pk or 'new'}"

from django.db import models
from .validators import ALLOWED_FILENAME, validate_file_size


class Attachment(models.Model):
    class ProcessingStatus(models.TextChoices):
        PENDING = "Pending", "Pending"
        PROCESSED = "Processed", "Processed"
        FAILED = "Failed", "Failed"

    email = models.ForeignKey("emails.Email", on_delete=models.PROTECT, related_name="attachments")
    original_filename = models.CharField(max_length=255, validators=[ALLOWED_FILENAME])
    file_path = models.TextField(help_text="Stored path or object key; file execution is never performed.")
    content_type = models.CharField(max_length=120, blank=True)
    file_size = models.PositiveBigIntegerField(validators=[validate_file_size])
    extracted_text = models.TextField(blank=True)
    processing_status = models.CharField(max_length=20, choices=ProcessingStatus.choices, default=ProcessingStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.original_filename

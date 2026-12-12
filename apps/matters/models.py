from django.db import models


class Matter(models.Model):
    class Status(models.TextChoices):
        OPEN = "Open", "Open"
        ON_HOLD = "On Hold", "On Hold"
        COMPLETED = "Completed", "Completed"
        CLOSED = "Closed", "Closed"

    matter_reference = models.CharField(max_length=50, unique=True)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="matters")
    service_type = models.CharField(max_length=120)
    financial_year = models.CharField(max_length=20, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["matter_reference"]

    def __str__(self):
        return self.matter_reference

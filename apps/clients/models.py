from django.db import models


class Client(models.Model):
    class Status(models.TextChoices):
        PROSPECTIVE = "Prospective", "Prospective"
        ACTIVE = "Active", "Active"
        INACTIVE = "Inactive", "Inactive"

    client_code = models.CharField(max_length=32, unique=True)
    client_name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["client_name"]

    def __str__(self):
        return f"{self.client_code} · {self.client_name}"

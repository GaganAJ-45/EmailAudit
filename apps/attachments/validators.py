from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

MAX_ATTACHMENT_BYTES = 25 * 1024 * 1024
ALLOWED_FILENAME = RegexValidator(
    regex=r"(?i)^.+\.(pdf|doc|docx|xls|xlsx|csv|jpg|jpeg|png|txt)$",
    message="Allowed file types: PDF, Word, Excel, CSV, JPG, PNG, and TXT.",
)


def validate_file_size(value):
    if value > MAX_ATTACHMENT_BYTES:
        raise ValidationError("Attachments must be 25 MB or smaller.")

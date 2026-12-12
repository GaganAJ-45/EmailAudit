"""Persist Ollama attempts without risking the saved source email."""
import logging

from django.conf import settings
from django.utils import timezone

from .models import Email
from .ollama_service import OllamaServiceError, analyze_email

logger = logging.getLogger(__name__)


def run_email_analysis(email_record):
    """Run one synchronous analysis attempt and persist its outcome."""
    email_record.ai_status = Email.AIStatus.PROCESSING
    email_record.ai_model_name = settings.OLLAMA_MODEL
    email_record.ai_error = ""
    email_record.save(update_fields=["ai_status", "ai_model_name", "ai_error", "updated_at"])

    try:
        analysis = analyze_email(email_record.body)
    except OllamaServiceError as exc:
        email_record.ai_status = Email.AIStatus.FAILED
        email_record.ai_error = str(exc)
        email_record.save(update_fields=["ai_status", "ai_error", "updated_at"])
        return False
    except Exception:
        logger.exception("Unexpected error analyzing email id=%s", email_record.pk)
        email_record.ai_status = Email.AIStatus.FAILED
        email_record.ai_error = "An unexpected error occurred during local AI analysis. You can retry the analysis."
        email_record.save(update_fields=["ai_status", "ai_error", "updated_at"])
        return False

    email_record.ai_category = analysis["category"]
    email_record.ai_priority = analysis["priority"]
    email_record.ai_summary = analysis["summary"]
    email_record.ai_issue_description = analysis["issue_description"]
    email_record.ai_client_name = analysis["client_name"]
    email_record.ai_matter_reference = analysis["matter_reference"]
    email_record.ai_action_items = analysis["action_items"]
    email_record.ai_deadline = analysis["deadline"]
    email_record.ai_sentiment = analysis["sentiment"]
    email_record.ai_confidence = analysis["confidence"]
    email_record.ai_analyzed_at = timezone.now()
    email_record.ai_status = Email.AIStatus.PROCESSED
    email_record.ai_error = ""
    email_record.save(update_fields=[
        "ai_category", "ai_priority", "ai_summary", "ai_issue_description", "ai_client_name",
        "ai_matter_reference", "ai_action_items", "ai_deadline", "ai_sentiment", "ai_confidence",
        "ai_analyzed_at", "ai_status", "ai_error", "updated_at",
    ])
    from apps.tickets.services.ticket_generator import generate_ticket_for_email

    generate_ticket_for_email(email_record)
    email_record.refresh_from_db(fields=["ticket_generation_status", "ticket_generation_error"])
    return True

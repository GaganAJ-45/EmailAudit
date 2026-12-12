"""Create one idempotent ticket from a successfully analyzed email."""
import logging

from django.db import IntegrityError, transaction

from apps.clients.models import Client
from apps.emails.models import Email
from apps.matters.models import Matter
from apps.tickets.models import Ticket

logger = logging.getLogger(__name__)

PRIORITY_MAP = {
    "Critical": Ticket.Priority.URGENT,
    "High": Ticket.Priority.HIGH,
    "Medium": Ticket.Priority.NORMAL,
    "Low": Ticket.Priority.LOW,
}


def _match_client(email_record):
    if email_record.client_id:
        return email_record.client
    client_name = (email_record.ai_client_name or "").strip()
    if not client_name:
        return None
    matches = Client.objects.filter(client_name__iexact=client_name, status=Client.Status.ACTIVE)
    return matches.first() if matches.count() == 1 else None


def _match_matter(email_record, client):
    if email_record.matter_id:
        matter = email_record.matter
    else:
        reference = (email_record.ai_matter_reference or "").strip()
        if not reference:
            return client, None
        matches = Matter.objects.filter(matter_reference__iexact=reference)
        matter = matches.first() if matches.count() == 1 else None

    if not matter:
        return client, None
    if client and matter.client_id != client.pk:
        return client, None
    return client or matter.client, matter


def _ticket_title(email_record):
    subject = (email_record.subject or "").strip()
    summary = (email_record.ai_summary or "").strip()
    if subject and summary:
        title = f"{subject} — {summary}"
    else:
        title = subject or summary or f"Email request {email_record.pk}"
    return title[:250]


def _record_failure(email_record, message):
    email_record.ticket_generation_status = Email.TicketGenerationStatus.FAILED
    email_record.ticket_generation_error = message[:4000]
    email_record.save(update_fields=["ticket_generation_status", "ticket_generation_error", "updated_at"])


def generate_ticket_for_email(email_record):
    """Return an existing or newly created ticket; never create two for one email."""
    if email_record.ai_status != Email.AIStatus.PROCESSED:
        _record_failure(email_record, "Ticket generation requires a successfully validated AI analysis.")
        return None

    email_record.ticket_generation_status = Email.TicketGenerationStatus.PROCESSING
    email_record.ticket_generation_error = ""
    email_record.save(update_fields=["ticket_generation_status", "ticket_generation_error", "updated_at"])

    try:
        with transaction.atomic():
            locked_email = Email.objects.select_for_update().get(pk=email_record.pk)
            existing = Ticket.objects.filter(source_email=locked_email).first()
            if existing:
                locked_email.ticket_generation_status = Email.TicketGenerationStatus.GENERATED
                locked_email.ticket_generation_error = ""
                locked_email.save(update_fields=["ticket_generation_status", "ticket_generation_error", "updated_at"])
                email_record.ticket_generation_status = locked_email.ticket_generation_status
                email_record.ticket_generation_error = ""
                return existing

            client = _match_client(locked_email)
            client, matter = _match_matter(locked_email, client)
            category = locked_email.ai_category if locked_email.ai_category in Ticket.Category.values else Ticket.Category.OTHER
            priority = PRIORITY_MAP.get(locked_email.ai_priority, Ticket.Priority.NORMAL)
            values = {
                "title": _ticket_title(locked_email),
                "description": locked_email.ai_issue_description,
                "client": client,
                "matter": matter,
                "source_email": locked_email,
                "category": category,
                "priority": priority,
                "status": Ticket.Status.RECEIVED,
            }

            ticket = None
            for attempt in range(3):
                try:
                    # Ticket.save() supplies the existing TKT-date-random format;
                    # its unique database constraint remains the final guard.
                    with transaction.atomic():
                        ticket = Ticket.objects.create(**values)
                    break
                except IntegrityError:
                    ticket = Ticket.objects.filter(source_email=locked_email).first()
                    if ticket:
                        break
                    if attempt == 2:
                        raise

            locked_email.ticket_generation_status = Email.TicketGenerationStatus.GENERATED
            locked_email.ticket_generation_error = ""
            locked_email.save(update_fields=["ticket_generation_status", "ticket_generation_error", "updated_at"])
            email_record.ticket_generation_status = locked_email.ticket_generation_status
            email_record.ticket_generation_error = ""
            return ticket
    except Exception:
        logger.exception("Ticket generation failed for email id=%s", email_record.pk)
        _record_failure(email_record, "Ticket generation failed. The email and AI analysis are saved; retry is safe.")
        return None

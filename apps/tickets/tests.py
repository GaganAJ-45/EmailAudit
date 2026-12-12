from django.db import IntegrityError, connection, transaction
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.approvals.models import Approval
from apps.attachments.models import Attachment
from apps.audit_logs.models import AuditLog
from apps.clients.models import Client
from apps.emails.models import Email
from apps.employees.models import Employee
from apps.matters.models import Matter
from apps.tickets.models import Ticket
from apps.assignments.models import Assignment
from apps.emails.ai_workflow import run_email_analysis
from apps.emails.ollama_service import OllamaServiceError
from apps.tickets.services.ticket_generator import generate_ticket_for_email
from unittest.mock import patch


class PhaseTwoModelTests(TestCase):
    def setUp(self):
        self.client_record = Client.objects.create(client_code="C-100", client_name="Example Co")
        self.employee = Employee.objects.create(employee_code="E-100", employee_name="A. Auditor", email="auditor@example.com")
        self.other_employee = Employee.objects.create(employee_code="E-101", employee_name="B. Reviewer", email="reviewer@example.com")
        self.matter = Matter.objects.create(matter_reference="M-100", client=self.client_record, service_type="Audit", financial_year="2026-27")
        self.email = Email.objects.create(
            external_message_id="external-100", sender="contact@example.com", recipient="audit@example.com",
            subject="Annual audit", body="Please begin the audit", received_at=timezone.now(),
            client=self.client_record, matter=self.matter,
        )

    def test_sqlite_connection_and_initial_records(self):
        connection.ensure_connection()
        self.assertIn("sqlite", connection.vendor)
        self.assertEqual(Client.objects.get(client_code="C-100"), self.client_record)
        self.assertEqual(self.client_record.matters.get(), self.matter)

    def test_email_duplicate_detection_and_attachment_association(self):
        self.assertEqual(Email.objects.get(external_message_id="external-100"), self.email)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Email.objects.create(external_message_id="external-100", sender="x@example.com", recipient="y@example.com", received_at=timezone.now())
        attachment = Attachment.objects.create(email=self.email, original_filename="records.pdf", file_path="inbox/records.pdf", content_type="application/pdf", file_size=1024)
        self.assertEqual(self.email.attachments.get(), attachment)

    def test_attachment_validates_extension_and_size(self):
        bad_extension = Attachment(email=self.email, original_filename="script.exe", file_path="script.exe", file_size=1)
        with self.assertRaises(ValidationError):
            bad_extension.save()
        oversized = Attachment(email=self.email, original_filename="large.pdf", file_path="large.pdf", file_size=26 * 1024 * 1024)
        with self.assertRaises(ValidationError):
            oversized.save()

    def test_ticket_relationships_unique_number_and_audit(self):
        ticket = Ticket.objects.create(title="Prepare audit", client=self.client_record, matter=self.matter, source_email=self.email)
        self.assertTrue(ticket.ticket_number.startswith("TKT-"))
        self.assertEqual(ticket.client, self.client_record)
        self.assertEqual(ticket.matter, self.matter)
        self.assertEqual(ticket.source_email, self.email)
        self.assertTrue(AuditLog.objects.filter(entity_type="Ticket", entity_id=str(ticket.pk), action="generated_from_email").exists())

        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.create(ticket_number=ticket.ticket_number, title="Duplicate", client=self.client_record)
        ticket.status = Ticket.Status.IN_PROGRESS
        ticket.save()
        self.assertTrue(AuditLog.objects.filter(entity_id=str(ticket.pk), action="updated", description__contains="status").exists())

    def test_assignment_history_and_approval(self):
        ticket = Ticket.objects.create(title="Review filing", client=self.client_record)
        first = Assignment.objects.create(ticket=ticket, employee=self.employee, assignment_reason="Initial allocation")
        second = Assignment.objects.create(ticket=ticket, employee=self.other_employee, assignment_reason="Reassignment")
        self.assertEqual(ticket.assignments.count(), 2)
        self.assertEqual(first.employee, self.employee)
        self.assertEqual(second.employee, self.other_employee)
        approval = Approval.objects.create(ticket=ticket, approval_type="Client communication")
        self.assertEqual(ticket.approvals.get(), approval)


class AutomaticTicketGenerationTests(TestCase):
    def setUp(self):
        self.client_record = Client.objects.create(client_code="C-GEN", client_name="Acme Audit Ltd")
        self.matter = Matter.objects.create(
            matter_reference="MAT-2026-44", client=self.client_record,
            service_type="GST", financial_year="2026-27",
        )
        self.email = Email.objects.create(
            sender="finance@acme.example", recipient="audit@firm.example",
            subject="GST return query", body="Please review our return.", received_at=timezone.now(),
            processing_status=Email.ProcessingStatus.PROCESSED,
            ai_status=Email.AIStatus.PROCESSED,
            ai_category=Email.AICategory.BILLING,
            ai_priority=Email.AIPriority.CRITICAL,
            ai_summary="The client asks about a GST return.",
            ai_issue_description="Review the client's GST return query.",
            ai_client_name="Acme Audit Ltd",
            ai_matter_reference="MAT-2026-44",
            ai_action_items=["Review the return"],
            ai_deadline=None,
            ai_sentiment=Email.AISentiment.NEUTRAL,
            ai_confidence=0.9,
        )

    def test_generation_maps_analysis_and_links_email_client_matter(self):
        ticket = generate_ticket_for_email(self.email)
        self.assertIsNotNone(ticket)
        self.assertTrue(ticket.ticket_number.startswith("TKT-"))
        self.assertRegex(ticket.ticket_number, r"^TKT-\d{8}-[0-9A-F]{8}$")
        self.assertIn("GST return query", ticket.title)
        self.assertIn("client asks about a GST return", ticket.title)
        self.assertEqual(ticket.description, self.email.ai_issue_description)
        self.assertEqual(ticket.category, Ticket.Category.BILLING)
        self.assertEqual(ticket.priority, Ticket.Priority.URGENT)
        self.assertEqual(ticket.status, Ticket.Status.RECEIVED)
        self.assertEqual(ticket.client, self.client_record)
        self.assertEqual(ticket.matter, self.matter)
        self.assertEqual(ticket.source_email, self.email)
        self.email.refresh_from_db()
        self.assertEqual(self.email.ticket_generation_status, Email.TicketGenerationStatus.GENERATED)
        log = AuditLog.objects.get(entity_type="Ticket", entity_id=str(ticket.pk))
        self.assertEqual(log.action, "generated_from_email")
        self.assertIn(str(self.email.pk), log.description)

    def test_same_email_returns_existing_ticket_and_does_not_duplicate_audit(self):
        first = generate_ticket_for_email(self.email)
        second = generate_ticket_for_email(self.email)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Ticket.objects.filter(source_email=self.email).count(), 1)
        self.assertEqual(AuditLog.objects.filter(entity_type="Ticket", entity_id=str(first.pk)).count(), 1)

    def test_missing_or_ambiguous_client_and_matter_are_not_guessed(self):
        Client.objects.create(client_code="C-GEN-DUP", client_name="Acme Audit Ltd")
        self.email.ai_matter_reference = ""
        self.email.matter = None
        self.email.save(update_fields=["ai_matter_reference", "matter", "updated_at"])
        ticket = generate_ticket_for_email(self.email)
        self.assertIsNotNone(ticket)
        self.assertIsNone(ticket.client)
        self.assertIsNone(ticket.matter)

    def test_unique_matter_reference_can_safely_supply_its_client(self):
        self.email.ai_client_name = None
        self.email.save(update_fields=["ai_client_name", "updated_at"])
        ticket = generate_ticket_for_email(self.email)
        self.assertEqual(ticket.matter, self.matter)
        self.assertEqual(ticket.client, self.client_record)

    def test_failed_ticket_write_preserves_analysis_and_can_be_retried(self):
        with patch("apps.tickets.services.ticket_generator.Ticket.objects.create", side_effect=RuntimeError("temporary write failure")):
            failed = generate_ticket_for_email(self.email)
        self.assertIsNone(failed)
        self.email.refresh_from_db()
        self.assertEqual(self.email.ai_status, Email.AIStatus.PROCESSED)
        self.assertEqual(self.email.body, "Please review our return.")
        self.assertEqual(self.email.ai_summary, "The client asks about a GST return.")
        self.assertEqual(self.email.ticket_generation_status, Email.TicketGenerationStatus.FAILED)
        self.assertTrue(self.email.ticket_generation_error)

        response = self.client.post(reverse("email-retry-ticket", args=[self.email.pk]))
        self.assertEqual(response.status_code, 302)
        self.email.refresh_from_db()
        self.assertEqual(self.email.ticket_generation_status, Email.TicketGenerationStatus.GENERATED)
        self.assertEqual(Ticket.objects.filter(source_email=self.email).count(), 1)

    def test_ai_failure_never_generates_ticket(self):
        self.email.ai_status = Email.AIStatus.PENDING
        self.email.save(update_fields=["ai_status", "updated_at"])
        with patch("apps.emails.ai_workflow.analyze_email", side_effect=OllamaServiceError("Ollama unavailable.")):
            self.assertFalse(run_email_analysis(self.email))
        self.email.refresh_from_db()
        self.assertEqual(self.email.ai_status, Email.AIStatus.FAILED)
        self.assertEqual(self.email.ticket_generation_status, Email.TicketGenerationStatus.PENDING)
        self.assertFalse(Ticket.objects.filter(source_email=self.email).exists())

    def test_successful_ai_analysis_generates_ticket_automatically(self):
        self.email.ai_status = Email.AIStatus.PENDING
        self.email.save(update_fields=["ai_status", "updated_at"])
        analysis = {
            "category": Email.AICategory.BILLING,
            "priority": Email.AIPriority.HIGH,
            "summary": "Review the return.",
            "issue_description": "Check the submitted GST return.",
            "client_name": "Acme Audit Ltd",
            "matter_reference": "MAT-2026-44",
            "action_items": ["Review the return"],
            "deadline": None,
            "sentiment": Email.AISentiment.NEUTRAL,
            "confidence": 0.95,
        }
        with patch("apps.emails.ai_workflow.analyze_email", return_value=analysis):
            self.assertTrue(run_email_analysis(self.email))
        self.email.refresh_from_db()
        ticket = Ticket.objects.get(source_email=self.email)
        self.assertEqual(self.email.ai_status, Email.AIStatus.PROCESSED)
        self.assertEqual(self.email.ticket_generation_status, Email.TicketGenerationStatus.GENERATED)
        self.assertEqual(ticket.priority, Ticket.Priority.HIGH)

    def test_generated_ticket_detail_is_public_and_shows_source_email(self):
        ticket = generate_ticket_for_email(self.email)
        response = self.client.get(reverse("public-ticket-detail", args=[ticket.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, ticket.ticket_number)
        self.assertContains(response, "Acme Audit Ltd")
        self.assertContains(response, "GST return query")

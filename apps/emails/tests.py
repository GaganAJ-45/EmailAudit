import json
from unittest.mock import Mock, patch

import requests
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.emails.models import Email
from apps.emails.processing import content_fingerprint, extract_metadata
from apps.emails.ollama_service import OllamaServiceError, analyze_email


SAMPLE_EMAIL = (
    "From: Finance Team <finance@example.com>\n"
    "To: Client One <client@example.com>, reviewer@example.com\n"
    "CC: manager@example.com\n"
    "Subject: Quarterly records\n"
    "Date: Tue, 10 Mar 2026 10:15:00 +0530\n"
    "\n"
    "Hello team,\n"
    "Please find the records below.\n"
    "Line two keeps its place.\n"
)
VALID_ANALYSIS = {
    "category": "Billing",
    "priority": "Medium",
    "summary": "The client asks about an invoice.",
    "issue_description": "The client requests clarification about a recent invoice.",
    "client_name": "Example Client",
    "matter_reference": "MAT-2026-01",
    "action_items": ["Review the invoice", "Reply to the client"],
    "deadline": None,
    "sentiment": "Neutral",
    "confidence": 0.92,
}


class ManualEmailInputTests(TestCase):
    @patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS)
    def test_process_page_accepts_complete_email_and_preserves_original_text(self, mock_analyze):
        response = self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        self.assertEqual(response.status_code, 302)
        record = Email.objects.get()
        self.assertEqual(record.body, SAMPLE_EMAIL)
        self.assertEqual(record.sender, "finance@example.com")
        self.assertEqual(record.recipient, "client@example.com, reviewer@example.com")
        self.assertEqual(record.cc, "manager@example.com")
        self.assertEqual(record.subject, "Quarterly records")
        self.assertEqual(record.processing_status, Email.ProcessingStatus.PROCESSED)
        self.assertEqual(record.ai_status, Email.AIStatus.PROCESSED)
        self.assertEqual(record.ai_category, "Billing")
        self.assertEqual(record.ai_action_items, VALID_ANALYSIS["action_items"])
        mock_analyze.assert_called_once_with(SAMPLE_EMAIL)
        self.assertEqual(response["Location"], reverse("email-detail", args=[record.pk]))

    def test_empty_and_whitespace_only_input_are_rejected(self):
        for value in ("", " \r\n\t "):
            with self.subTest(value=value):
                response = self.client.post(reverse("process-email"), {"email_text": value})
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Paste the email content before processing.")
        self.assertEqual(Email.objects.count(), 0)

    @patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS)
    def test_headers_are_optional_and_body_only_content_is_saved(self, mock_analyze):
        response = self.client.post(reverse("process-email"), {"email_text": "A plain multiline note\nwithout headers."})
        self.assertEqual(response.status_code, 302)
        record = Email.objects.get()
        self.assertEqual(record.sender, "")
        self.assertEqual(record.recipient, "")
        self.assertEqual(record.subject, "")
        self.assertIn("\n", record.body)
        self.assertIsNotNone(record.received_at)

    @patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS)
    def test_same_normalized_email_is_not_processed_twice(self, mock_analyze):
        first = self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        second = self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL.replace("\n", "\r\n") + "\r\n"})
        self.assertEqual(first["Location"], second["Location"])
        self.assertEqual(Email.objects.count(), 1)
        self.assertTrue(Email.objects.get().content_fingerprint)
        mock_analyze.assert_called_once()

    @patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS)
    def test_similar_messages_with_different_headers_are_distinct(self, mock_analyze):
        self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        other = SAMPLE_EMAIL.replace("finance@example.com", "other@example.com").replace("Quarterly records", "Quarterly records - follow-up")
        self.client.post(reverse("process-email"), {"email_text": other})
        self.assertEqual(Email.objects.count(), 2)

    def test_metadata_extraction_parses_date_and_missing_headers(self):
        metadata = extract_metadata(SAMPLE_EMAIL)
        self.assertEqual(metadata["sender"], "finance@example.com")
        self.assertEqual(metadata["subject"], "Quarterly records")
        self.assertEqual(metadata["received_at"].utcoffset().total_seconds(), 5.5 * 3600)
        self.assertEqual(extract_metadata("Body only") ["sender"], "")
        self.assertEqual(len(content_fingerprint(SAMPLE_EMAIL)), 64)

    @patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS)
    def test_email_history_and_original_content_detail(self, mock_analyze):
        self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        record = Email.objects.get()
        history = self.client.get(reverse("email-history"))
        self.assertEqual(history.status_code, 200)
        self.assertContains(history, "Quarterly records")
        self.assertContains(history, "finance@example.com")
        detail = self.client.get(reverse("email-detail", args=[record.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Original pasted email")
        self.assertContains(detail, "Line two keeps its place.")


class OllamaServiceTests(TestCase):
    def _response(self, content):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"message": {"content": json.dumps(content)}}
        return response

    @override_settings(OLLAMA_BASE_URL="http://localhost:11434", OLLAMA_MODEL="llama3.2:3b", OLLAMA_TIMEOUT=120)
    @patch("apps.emails.ollama_service.requests.post")
    def test_successful_structured_json_and_chat_request(self, mock_post):
        mock_post.return_value = self._response(VALID_ANALYSIS)
        result = analyze_email(SAMPLE_EMAIL)
        self.assertEqual(result, VALID_ANALYSIS)
        args, kwargs = mock_post.call_args
        self.assertEqual(args[0], "http://localhost:11434/api/chat")
        self.assertEqual(kwargs["json"]["model"], "llama3.2:3b")
        self.assertIs(kwargs["json"]["stream"], False)
        self.assertEqual(kwargs["json"]["format"]["type"], "object")
        self.assertEqual(kwargs["timeout"], 120)
        self.assertIn("untrusted data", kwargs["json"]["messages"][0]["content"])
        self.assertEqual(json.loads(kwargs["json"]["messages"][1]["content"])["email_content"], SAMPLE_EMAIL)

    @patch("apps.emails.ollama_service.requests.post")
    def test_invalid_json_missing_fields_and_invalid_values_are_rejected(self, mock_post):
        mock_post.return_value.json.return_value = {"message": {"content": "{not-json"}}
        with self.assertRaisesRegex(OllamaServiceError, "invalid analysis JSON"):
            analyze_email(SAMPLE_EMAIL)

        mock_post.return_value = self._response({"category": "Billing"})
        with self.assertRaisesRegex(OllamaServiceError, "incomplete"):
            analyze_email(SAMPLE_EMAIL)

        invalid = dict(VALID_ANALYSIS, category="Legal Advice")
        mock_post.return_value = self._response(invalid)
        with self.assertRaisesRegex(OllamaServiceError, "unsupported category"):
            analyze_email(SAMPLE_EMAIL)

    @patch("apps.emails.ollama_service.requests.post", side_effect=requests.ConnectionError("refused"))
    def test_ollama_unavailable_is_reported(self, mock_post):
        with self.assertRaisesRegex(OllamaServiceError, "Could not connect"):
            analyze_email(SAMPLE_EMAIL)

    @patch("apps.emails.ollama_service.requests.post", side_effect=requests.Timeout())
    def test_request_timeout_is_reported(self, mock_post):
        with self.assertRaisesRegex(OllamaServiceError, "timed out"):
            analyze_email(SAMPLE_EMAIL)

    def test_successful_analysis_is_persisted_and_visible(self):
        with patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS):
            response = self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        record = Email.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(record.body, SAMPLE_EMAIL)
        self.assertEqual(record.ai_status, Email.AIStatus.PROCESSED)
        self.assertEqual(record.ai_model_name, "llama3.2:3b")
        self.assertIsNotNone(record.ai_analyzed_at)
        detail = self.client.get(reverse("email-detail", args=[record.pk]))
        self.assertContains(detail, "Billing")
        self.assertContains(detail, "The client asks about an invoice.")
        self.assertContains(detail, "0.92")

    def test_failed_analysis_keeps_original_email_and_saves_failure(self):
        with patch("apps.emails.ai_workflow.analyze_email", side_effect=OllamaServiceError("Could not connect to Ollama. Check that it is running locally.")):
            response = self.client.post(reverse("process-email"), {"email_text": SAMPLE_EMAIL})
        record = Email.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(record.body, SAMPLE_EMAIL)
        self.assertEqual(record.ai_status, Email.AIStatus.FAILED)
        self.assertIn("Could not connect", record.ai_error)
        self.assertContains(self.client.get(response["Location"]), "Retry AI analysis")

    def test_failed_analysis_can_be_retried(self):
        record = Email.objects.create(
            body=SAMPLE_EMAIL, sender="finance@example.com", recipient="client@example.com",
            subject="Quarterly records", received_at=extract_metadata(SAMPLE_EMAIL)["received_at"],
            content_fingerprint=content_fingerprint(SAMPLE_EMAIL), processing_status=Email.ProcessingStatus.PROCESSED,
            ai_status=Email.AIStatus.FAILED, ai_error="Ollama unavailable.",
        )
        with patch("apps.emails.ai_workflow.analyze_email", return_value=VALID_ANALYSIS) as mock_analyze:
            response = self.client.post(reverse("email-retry-analysis", args=[record.pk]))
        record.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(record.ai_status, Email.AIStatus.PROCESSED)
        self.assertEqual(record.ai_error, "")
        self.assertEqual(record.body, SAMPLE_EMAIL)
        mock_analyze.assert_called_once_with(SAMPLE_EMAIL)

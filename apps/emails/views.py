from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .ai_workflow import run_email_analysis
from .forms import ProcessEmailForm
from .models import Email
from .processing import content_fingerprint, extract_metadata
from apps.tickets.services.ticket_generator import generate_ticket_for_email
from apps.tickets.models import Ticket


@require_http_methods(["GET", "POST"])
def process_email(request):
    if request.method == "POST":
        form = ProcessEmailForm(request.POST)
        if form.is_valid():
            original_content = form.cleaned_data["email_text"]
            fingerprint = content_fingerprint(original_content)
            email_record, created = Email.objects.get_or_create(
                content_fingerprint=fingerprint,
                defaults={
                    **extract_metadata(original_content),
                    "body": original_content,
                    "processing_status": Email.ProcessingStatus.PROCESSED,
                },
            )
            if created or email_record.ai_status == Email.AIStatus.PENDING:
                if run_email_analysis(email_record):
                    messages.success(request, "Email was saved and analyzed by the local AI model.")
                else:
                    messages.error(request, f"Email was saved, but AI analysis failed: {email_record.ai_error}")
            else:
                messages.info(request, "This email was already submitted. The existing record is shown below.")
            return redirect("email-detail", pk=email_record.pk)
    else:
        form = ProcessEmailForm()
    return render(request, "emails/process_email.html", {"form": form})


def email_history(request):
    emails = Email.objects.all().order_by("-created_at")
    return render(request, "emails/email_history.html", {"emails": emails})


def email_detail(request, pk):
    email_record = get_object_or_404(Email, pk=pk)
    ticket = Ticket.objects.filter(source_email=email_record).first()
    return render(request, "emails/email_detail.html", {"email_record": email_record, "ticket": ticket})


@require_POST
def retry_email_analysis(request, pk):
    email_record = get_object_or_404(Email, pk=pk)
    if email_record.ai_status not in {Email.AIStatus.PENDING, Email.AIStatus.FAILED}:
        messages.info(request, "Only pending or failed AI analysis can be started or retried.")
    elif run_email_analysis(email_record):
        messages.success(request, "AI analysis completed successfully.")
    else:
        messages.error(request, f"AI analysis failed again: {email_record.ai_error}")
    return redirect("email-detail", pk=email_record.pk)


@require_POST
def retry_ticket_generation(request, pk):
    email_record = get_object_or_404(Email, pk=pk)
    if email_record.ai_status != Email.AIStatus.PROCESSED:
        messages.error(request, "A ticket can only be generated after successful AI analysis.")
    elif email_record.ticket_generation_status == Email.TicketGenerationStatus.GENERATED:
        messages.info(request, "A ticket has already been generated for this email.")
    else:
        ticket = generate_ticket_for_email(email_record)
        if ticket:
            messages.success(request, f"Ticket {ticket.ticket_number} is ready.")
        else:
            email_record.refresh_from_db(fields=["ticket_generation_status", "ticket_generation_error"])
            messages.error(request, f"Ticket generation failed: {email_record.ticket_generation_error}")
    return redirect("email-detail", pk=email_record.pk)

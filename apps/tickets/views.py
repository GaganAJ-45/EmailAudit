from django.shortcuts import get_object_or_404, render

from .models import Ticket


def public_ticket_detail(request, pk):
    ticket = get_object_or_404(
        Ticket.objects.select_related("client", "matter", "source_email"),
        pk=pk,
    )
    return render(request, "tickets/public_ticket_detail.html", {"ticket": ticket})

from django.contrib import messages
from django.contrib.auth.views import LoginView
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.approvals.models import Approval
from apps.assignments.models import Assignment
from apps.clients.models import Client
from apps.employees.models import Employee
from apps.tickets.models import Ticket
from .access import can_assign_tickets, can_review_approval, can_view_ticket, employee_department, role_required, user_role


class AuditProLoginView(LoginView):
    template_name = "registration/login.html"

    def get_success_url(self):
        requested = self.get_redirect_url()
        return requested or reverse("dashboard")


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/home.html")


@login_required
@role_required("Admin", "Partner", "Manager", "Employee")
def dashboard(request):
    role = user_role(request.user)
    tickets = Ticket.objects.all()
    context = {"role": role}
    today = timezone.localdate()
    closed_statuses = [Ticket.Status.CLOSED, Ticket.Status.REJECTED]

    if role == "Admin":
        context.update(total_employees=Employee.objects.count(), total_clients=Client.objects.count(),
                       total_tickets=tickets.count(), active_tickets=tickets.exclude(status__in=closed_statuses).count())
    elif role == "Partner":
        context.update(total_tickets=tickets.count(), pending_approvals=Approval.objects.filter(approval_status=Approval.Status.PENDING).count(),
                       overdue_tickets=tickets.filter(due_date__lt=today).exclude(status__in=closed_statuses).count(),
                       workload=tickets.values("assigned_employee__employee_name").annotate(total=Count("id")).order_by("assigned_employee__employee_name"),
                       pending_approval_rows=Approval.objects.filter(approval_status=Approval.Status.PENDING).select_related("ticket"))
    elif role == "Manager":
        department = employee_department(request.user)
        members = Employee.objects.filter(department=department) if department else Employee.objects.none()
        team_tickets = tickets.filter(assigned_employee__in=members)
        context.update(team_members=members.count(), team_tickets=team_tickets.count(),
                       pending_reviews=team_tickets.filter(Q(status=Ticket.Status.READY_FOR_REVIEW) | Q(approvals__approval_status=Approval.Status.PENDING)).distinct().count(),
                       overdue_assignments=Assignment.objects.filter(employee__in=members, ticket__due_date__lt=today).exclude(ticket__status__in=closed_statuses).values("ticket_id").distinct().count(),
                       pending_approval_rows=Approval.objects.filter(ticket__in=team_tickets, approval_status=Approval.Status.PENDING).select_related("ticket"))
    else:
        my_tickets = tickets.filter(assigned_employee__user=request.user)
        context.update(my_tickets=my_tickets, in_progress=my_tickets.filter(status=Ticket.Status.IN_PROGRESS).count(),
                       pending_tasks=my_tickets.exclude(status__in=[Ticket.Status.CLOSED, Ticket.Status.REJECTED]).count(),
                       completed_tickets=my_tickets.filter(status__in=[Ticket.Status.COMPLETED_PENDING_VERIFICATION, Ticket.Status.CLOSED]).count())
    return render(request, "core/dashboard.html", context)


@login_required
def ticket_list(request):
    role = user_role(request.user)
    if role in {"Admin", "Partner"}:
        tickets = Ticket.objects.all()
    elif role == "Manager":
        department = employee_department(request.user)
        tickets = Ticket.objects.filter(assigned_employee__department=department) if department else Ticket.objects.none()
    elif role == "Employee":
        tickets = Ticket.objects.filter(assigned_employee__user=request.user)
    else:
        return HttpResponseForbidden("You do not have permission to view tickets.")
    return render(request, "core/ticket_list.html", {"tickets": tickets.select_related("client", "matter", "assigned_employee")})


@login_required
def ticket_detail(request, pk):
    ticket = get_object_or_404(Ticket.objects.select_related("client", "matter", "assigned_employee"), pk=pk)
    if not can_view_ticket(request.user, ticket):
        return HttpResponseForbidden("You do not have permission to view this ticket.")
    role = user_role(request.user)
    employees = Employee.objects.filter(is_active=True)
    if role == "Manager":
        employees = employees.filter(department=employee_department(request.user))
    return render(request, "core/ticket_detail.html", {"ticket": ticket, "can_assign": role in {"Admin", "Partner", "Manager"}, "employees": employees})


@login_required
@require_POST
def assign_ticket(request, pk):
    ticket = get_object_or_404(Ticket, pk=pk)
    if user_role(request.user) not in {"Admin", "Partner", "Manager"}:
        return HttpResponseForbidden("You do not have permission to assign tickets.")
    if user_role(request.user) == "Manager" and not can_view_ticket(request.user, ticket):
        return HttpResponseForbidden("You cannot reassign a ticket outside your team.")
    try:
        employee = Employee.objects.get(pk=request.POST.get("employee_id"), is_active=True)
    except (Employee.DoesNotExist, ValueError, TypeError):
        return HttpResponseBadRequest("Select an active employee.")
    if not can_assign_tickets(request.user, employee):
        return HttpResponseForbidden("You cannot assign tickets outside your authorized team.")
    Assignment.objects.create(ticket=ticket, employee=employee, assigned_by=request.user, assignment_reason=request.POST.get("reason", ""))
    ticket.assigned_employee = employee
    ticket.status = Ticket.Status.ASSIGNED
    ticket.save(update_fields=["assigned_employee", "status", "updated_at"])
    messages.success(request, f"{ticket.ticket_number} was assigned to {employee.employee_name}.")
    return redirect("ticket-detail", pk=ticket.pk)


@login_required
@require_POST
def review_approval(request, pk):
    approval = get_object_or_404(Approval.objects.select_related("ticket__assigned_employee"), pk=pk)
    if not can_review_approval(request.user, approval):
        return HttpResponseForbidden("You do not have permission to review this approval.")
    if approval.approval_status != Approval.Status.PENDING:
        return HttpResponseBadRequest("This approval has already been reviewed.")
    decision = request.POST.get("decision")
    if decision not in {Approval.Status.APPROVED, Approval.Status.REJECTED}:
        return HttpResponseBadRequest("Choose Approved or Rejected.")
    approval.approval_status = decision
    approval.approved_by = request.user
    approval.reviewed_at = timezone.now()
    approval.comments = request.POST.get("comments", approval.comments)
    approval.save(update_fields=["approval_status", "approved_by", "reviewed_at", "comments"])
    messages.success(request, "Approval decision recorded.")
    return redirect("dashboard")


@login_required
@role_required("Admin", "Partner", "Manager")
def reports(request):
    return render(request, "core/reports.html", {"role": user_role(request.user)})


@login_required
@role_required("Admin", "Manager")
def team(request):
    department = employee_department(request.user) if user_role(request.user) == "Manager" else ""
    employees = Employee.objects.all() if user_role(request.user) == "Admin" else (Employee.objects.filter(department=department) if department else Employee.objects.none())
    return render(request, "core/team.html", {"employees": employees})

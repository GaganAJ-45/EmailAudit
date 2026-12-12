from functools import wraps

from django.core.exceptions import ObjectDoesNotExist
from django.http import HttpResponseForbidden

ROLE_NAMES = ("Admin", "Partner", "Manager", "Employee")


def user_role(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser or user.groups.filter(name="Admin").exists():
        return "Admin"
    for role in ROLE_NAMES[1:]:
        if user.groups.filter(name=role).exists():
            return role
    return None


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if user_role(request.user) not in roles:
                return HttpResponseForbidden("You do not have permission to access this page.")
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


def employee_department(user):
    try:
        return user.employee_profile.department
    except (AttributeError, ObjectDoesNotExist):
        return ""


def can_view_ticket(user, ticket):
    role = user_role(user)
    if role in {"Admin", "Partner"}:
        return True
    if role == "Manager":
        department = employee_department(user)
        return bool(department and ticket.assigned_employee_id and
                    ticket.assigned_employee.department == department)
    if role == "Employee":
        return ticket.assigned_employee_id is not None and ticket.assigned_employee.user_id == user.pk
    return False


def can_assign_tickets(user, employee=None):
    role = user_role(user)
    if role in {"Admin", "Partner"}:
        return True
    if role == "Manager":
        department = employee_department(user)
        return bool(department and employee and employee.department == department)
    return False


def can_review_approval(user, approval):
    role = user_role(user)
    if role in {"Admin", "Partner"}:
        return True
    if role == "Manager":
        department = employee_department(user)
        employee = approval.ticket.assigned_employee
        return bool(department and employee and employee.department == department)
    return False

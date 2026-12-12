from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


ROLE_PERMISSIONS = {
    "Partner": [
        "view_client", "view_employee", "view_matter", "view_email", "view_attachment",
        "view_ticket", "change_ticket", "view_assignment", "view_approval", "change_approval",
        "view_auditlog",
    ],
    "Manager": [
        "view_client", "view_employee", "view_matter", "view_ticket", "change_ticket",
        "view_assignment", "add_assignment", "change_assignment", "view_approval", "add_approval",
        "change_approval",
    ],
    "Employee": [
        "view_client", "view_matter", "view_ticket", "change_ticket", "view_approval", "add_approval",
    ],
}


class Command(BaseCommand):
    help = "Create the initial Audit Pro role groups and grant their Django model permissions."

    def handle(self, *args, **options):
        for role in ("Admin", "Partner", "Manager", "Employee"):
            group, created = Group.objects.get_or_create(name=role)
            if role == "Admin":
                permissions = Permission.objects.all()
            else:
                permissions = Permission.objects.filter(codename__in=ROLE_PERMISSIONS[role])
            group.permissions.set(permissions)
            state = "Created" if created else "Updated"
            self.stdout.write(f"{state} {role}: {permissions.count()} permissions")

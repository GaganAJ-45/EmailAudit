from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.approvals.models import Approval
from apps.assignments.models import Assignment
from apps.clients.models import Client
from apps.employees.models import Employee
from apps.tickets.models import Ticket

User = get_user_model()


class AuthenticationAndRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client_record = Client.objects.create(client_code="C-RBAC", client_name="RBAC Client")
        cls.tax_employee = Employee.objects.create(employee_code="E-TAX", employee_name="Tax Employee", email="tax@example.com", department="Tax")
        cls.other_employee = Employee.objects.create(employee_code="E-OTHER", employee_name="Other Employee", email="other@example.com", department="Audit")
        cls.employee_user = User.objects.create_user(username="employee", email="tax@example.com", password="StrongPass!234")
        cls.manager_user = User.objects.create_user(username="manager", email="manager@example.com", password="StrongPass!234")
        cls.partner_user = User.objects.create_user(username="partner", email="partner@example.com", password="StrongPass!234")
        cls.admin_user = User.objects.create_superuser(username="rootadmin", email="admin@example.com", password="StrongPass!234")
        cls.tax_employee.user = cls.employee_user
        cls.tax_employee.save()
        cls.manager_employee = Employee.objects.create(employee_code="E-MGR", employee_name="Tax Manager", email="manager-employee@example.com", department="Tax", user=cls.manager_user)
        for username, role in (("employee", "Employee"), ("manager", "Manager"), ("partner", "Partner")):
            group, _ = Group.objects.get_or_create(name=role)
            User.objects.get(username=username).groups.add(group)
        cls.own_ticket = Ticket.objects.create(title="Own tax return", client=cls.client_record, assigned_employee=cls.tax_employee)
        cls.team_ticket = Ticket.objects.create(title="Team audit", client=cls.client_record, assigned_employee=cls.manager_employee)
        cls.outside_ticket = Ticket.objects.create(title="Other department", client=cls.client_record, assigned_employee=cls.other_employee)
        cls.approval = Approval.objects.create(ticket=cls.own_ticket, approval_type="Client correspondence")

    def test_login_valid_invalid_logout_and_password_hashing(self):
        self.assertTrue(self.employee_user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(self.client.login(username="employee", password="StrongPass!234"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.client.post(reverse("logout"))
        self.assertFalse(self.client.session.get("_auth_user_id"))
        self.assertFalse(self.client.login(username="employee", password="wrong-password"))

    def test_anonymous_users_are_redirected_from_protected_pages(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertEqual(self.client.get(reverse("ticket-list")).status_code, 302)
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 302)

    def test_all_roles_can_open_their_role_dashboard(self):
        for username in ("rootadmin", "partner", "manager", "employee"):
            with self.subTest(role=username):
                self.client.force_login(User.objects.get(username=username))
                response = self.client.get(reverse("dashboard"))
                self.assertEqual(response.status_code, 200)
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.client.force_login(self.employee_user)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_admin_partner_manager_and_employee_ticket_access(self):
        self.client.force_login(self.admin_user)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.outside_ticket.pk])).status_code, 200)
        self.client.force_login(self.partner_user)
        self.assertEqual(self.client.get(reverse("ticket-list")).context["tickets"].count(), 3)
        self.client.force_login(self.manager_user)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.team_ticket.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.outside_ticket.pk])).status_code, 403)
        self.client.force_login(self.employee_user)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.own_ticket.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.team_ticket.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("ticket-detail", args=[self.outside_ticket.pk])).status_code, 403)
        visible = self.client.get(reverse("ticket-list")).context["tickets"]
        self.assertEqual(list(visible.values_list("pk", flat=True)), [self.own_ticket.pk])

    def test_employee_cannot_assign_or_review_approval(self):
        self.client.force_login(self.employee_user)
        assign_response = self.client.post(reverse("ticket-assign", args=[self.own_ticket.pk]), {"employee_id": self.other_employee.pk})
        approval_response = self.client.post(reverse("approval-review", args=[self.approval.pk]), {"decision": Approval.Status.APPROVED})
        self.assertEqual(assign_response.status_code, 403)
        self.assertEqual(approval_response.status_code, 403)
        self.assertEqual(Assignment.objects.count(), 0)
        self.approval.refresh_from_db()
        self.assertEqual(self.approval.approval_status, Approval.Status.PENDING)

    def test_manager_cannot_assign_outside_team_and_partner_can_review(self):
        self.client.force_login(self.manager_user)
        response = self.client.post(reverse("ticket-assign", args=[self.own_ticket.pk]), {"employee_id": self.other_employee.pk})
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.partner_user)
        response = self.client.post(reverse("approval-review", args=[self.approval.pk]), {"decision": Approval.Status.APPROVED})
        self.assertEqual(response.status_code, 302)
        self.approval.refresh_from_db()
        self.assertEqual(self.approval.approval_status, Approval.Status.APPROVED)

    def test_password_change_and_reset_pages(self):
        self.client.force_login(self.employee_user)
        self.assertEqual(self.client.get(reverse("password_change")).status_code, 200)
        response = self.client.post(reverse("password_change"), {"old_password": "StrongPass!234", "new_password1": "NewStrongPass!456", "new_password2": "NewStrongPass!456"})
        self.assertEqual(response.status_code, 302)
        self.employee_user.refresh_from_db()
        self.assertTrue(self.employee_user.check_password("NewStrongPass!456"))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_sends_development_email_and_confirm_template_renders(self):
        from django.core import mail
        response = self.client.post(reverse("password_reset"), {"email": "tax@example.com"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        reset_link = next(line for line in mail.outbox[0].body.splitlines() if "/accounts/reset/" in line)
        reset_path = "/accounts/reset/" + reset_link.split("/accounts/reset/", 1)[1]
        response = self.client.get(reset_path, follow=True)
        self.assertEqual(response.status_code, 200)
        confirm_path = response.redirect_chain[-1][0] if response.redirect_chain else reset_path
        response = self.client.post(confirm_path, {"new_password1": "ResetStrong!789", "new_password2": "ResetStrong!789"})
        self.assertEqual(response.status_code, 302)
        self.employee_user.refresh_from_db()
        self.assertTrue(self.employee_user.check_password("ResetStrong!789"))

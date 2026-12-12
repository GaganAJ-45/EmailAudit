# Architecture

The project uses Django (`config`) and Django apps grouped under `apps/`. Django's built-in auth, sessions, CSRF middleware, admin, ORM, and permissions provide the initial security and administration foundation. SQLite is the configured database.

## Responsibilities

- `config/`: settings, URL routing, WSGI/ASGI entry points, and optional Celery app.
- `apps/core/`: initial home page and root route.
- `apps/ai_engine/ollama.py`: reusable Ollama health-check interface, with timeout and connection/response error handling.
- `apps/clients/`, `employees/`, `matters/`, `emails/`, `attachments/`: client and operational records.
- `apps/tickets/`, `assignments/`, `approvals/`, `audit_logs/`: work items, assignment history, review requests, and ticket change records.
- `apps/core/access.py`: shared role lookup and object permission rules for ticket visibility, assignments, and approval review.
- `apps/core/management/commands/setup_roles.py`: idempotently creates the four role groups and grants Django model permissions.
- `apps/emails/processing.py`: parses common pasted email headers and calculates a normalized full-content fingerprint for duplicate detection.
- `apps/emails/views.py`: public manual submission, history, and original-content detail pages. No mailbox integration or file upload is involved.
- `apps/emails/ollama_service.py` and `ai_workflow.py`: local Ollama `/api/chat` requests, response validation, and saved AI status/result handling.
- `templates/`, `static/`: shared Django templates and responsive CSS.
- `media/`: configured upload destination for future features; no uploads are implemented yet.

These models establish the Phase 2 domain foundation. Email intake automation, ticket processing workflows, and AI classification remain for later phases.

## Authentication and roles

Authentication uses Django's built-in `auth.User` and session middleware. The Employee model already has a nullable one-to-one User link. Roles are Django Groups named Admin, Partner, Manager, and Employee. Run `python manage.py setup_roles` after migrations to provision them. Role dashboard and ticket endpoints use reusable access helpers; ticket object access is restricted by current employee assignment or manager department. Django Admin additionally requires `is_staff` and model permissions.

Celery reads the Redis URL from `REDIS_URL`; Django startup does not require a running Redis service. Attachments store metadata and a storage path only; file uploads and processing are not implemented.

Manual email intake stores the exact submitted source text in `Email.body`. Extracted metadata is stored in the existing sender, recipient, subject, and received date columns, with CC and a unique content fingerprint added by the `emails.0002` migration. Email intake/history/detail are public routes by request; ticket routes keep their existing authentication and role checks.

Ollama is configured through environment-backed Django settings and never sends email content to an external AI provider. `Email` stores the structured analysis, selected model, success timestamp, AI status, and any safe-to-display error. Analysis is synchronous in the web request; Celery is not part of this phase.

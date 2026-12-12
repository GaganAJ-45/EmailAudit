# Audit Pro – AI Ticket Intelligence

Audit Pro is a Django application for Murthy & Co. The current foundation includes Django authentication and admin, a starter page, SQLite persistence, initial business models, an Ollama health-check client, and optional Celery/Redis wiring. Automated AI classification and email workflows are not implemented yet.

## Requirements

Python 3.10 or newer. Redis is needed only to run Celery tasks. Ollama is optional until AI features are built.

## Local setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py setup_roles
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/ for the home page or `/admin/` for Django admin. SQLite is built into Python, so a first run needs no database service. Local development defaults to `DEBUG=true` so Django serves the CSS and JavaScript files. Before deployment, set `DJANGO_DEBUG=false` and a private `DJANGO_SECRET_KEY` in `.env`.

## User roles and accounts

The project uses Django's built-in `auth.User`; passwords are stored using Django's password hashers. `Employee.user` is a nullable one-to-one link, so associating a login with an employee never creates a duplicate employee automatically.

Run `python manage.py setup_roles` after migrations to create/update the `Admin`, `Partner`, `Manager`, and `Employee` groups and their model permissions. Create the first administrator with `createsuperuser`, then use Django Admin to create regular users, add each to the right group, and link the matching existing Employee record. Managers need an Employee profile with a department so the app can scope their team's tickets.

The built-in password reset uses Django's console email backend by default, so development reset links appear in the server terminal. Configure a real email backend for deployment. Only trusted admin users should have Django's `is_staff` flag; Django Admin requires it in addition to model permissions.

For an HTTPS deployment, set `SESSION_COOKIE_SECURE=true` and `CSRF_COOKIE_SECURE=true`, and configure a real secret key and production email backend. The default false cookie settings are for local HTTP development.

## Manual email intake

Open `/emails/process/`, paste the full email text (including any available headers), and choose **Process Email**. Header fields are optional. The application stores the exact pasted text, extracts From/To/CC/Subject/Date where possible, and shows the saved email. `/emails/history/` lists submitted emails, and each subject opens the original content. Re-submitting the same content with equivalent line endings returns the existing record. These email intake and history pages are public and do not require a login; the existing ticket pages retain their role-based access checks.

## Local Ollama analysis

Email submissions are analyzed with Ollama's local `/api/chat` endpoint. Configure `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and `OLLAMA_TIMEOUT` in `.env`; defaults are `http://localhost:11434`, `llama3.2:3b`, and 120 seconds. Start Ollama with `ollama serve` if it is not already running, then check the installed model with `ollama list`. The submit page stays in a processing state while the synchronous analysis runs. If Ollama is unavailable, the original email remains saved with a Failed AI status; open its detail page and use **Retry AI analysis** after Ollama is available. No external AI service is contacted.

## Celery worker

Start Redis, then run:

```powershell
 celery -A config worker --loglevel=INFO
```

Celery is optional for starting Django. The project discovers task modules when Celery is installed; no business tasks are defined yet.

## Ollama health check

Set `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, and optionally `OLLAMA_TIMEOUT` in `.env`. Future application code can call `apps.ai_engine.ollama.check_health()`. Ollama is not required to start Django.

## Tests and checks

```powershell
python manage.py check
python manage.py test
```

## Configuration

See [DATABASE_SETUP.md](DATABASE_SETUP.md) for SQLite setup and [ARCHITECTURE.md](ARCHITECTURE.md) for the project layout.

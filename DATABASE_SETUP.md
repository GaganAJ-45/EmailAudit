# SQLite database setup

The application uses Django's built-in SQLite backend and stores its database at `db.sqlite3` in the project root. SQLite is included with Python; there is no database server or extra connector to install.

After installing the Python requirements, apply schema changes with:

```powershell
python manage.py check
python manage.py migrate
```

These commands add unapplied Django migrations while preserving existing rows. Do not delete the database file or run `flush` to apply updates. Back up `db.sqlite3` before making manual database changes.

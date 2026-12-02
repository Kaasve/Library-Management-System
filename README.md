# Django Library Management System

A database-driven university library project built with Django and SQLite.
It supports member accounts, a normalized book catalogue, physical copies,
loans, returns, reservations and fines, with separate Admin and User access.

## Requirements

- Python 3.12 or later
- Dependencies listed in `requirements.txt`
- The project SQLite database with its existing `library_members` table

## Setup (Windows PowerShell)

Run these commands from the directory containing `manage.py`:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

The supplied local `db.sqlite3` contains the pre-existing unmanaged
`library_members` table, including the existing member record and upload
paths. Keep it when using the supplied data. A fresh clone without a database
can run migrations: migration `0006` creates an empty compatible member table
only if that table is absent. It leaves an existing table unchanged. To use
the supplied member record, restore a verified database copy and its matching
private uploads. Do not substitute
`db_backup_before_removing_member.sqlite3`; it is an older backup with a
different member table and records.

For local development you may set configuration in the current PowerShell
session before starting Django:

```powershell
$env:DJANGO_SECRET_KEY = "replace-with-a-long-random-local-value"
$env:DJANGO_DEBUG = "1"
$env:DJANGO_ALLOWED_HOSTS = "localhost,127.0.0.1"
```

The settings file has a coursework-only fallback for the secret and debug
mode. Never use that fallback when deploying the project.

Before applying migrations to a database with member data, make a separate
copy and verify it. Then run:

```powershell
python manage.py migrate
python manage.py check
python manage.py runserver
```

Open <http://127.0.0.1:8000/>. Django's admin site is at
<http://127.0.0.1:8000/admin/>. The project does not document or publish
account passwords. Create a superuser with `python manage.py createsuperuser`
when setting up a new authentication database, or assign an existing account
to the `Admin` group using Django's admin site. Signup assigns new accounts
to the `User` group.

## Roles and modules

- **Admin:** manage books, authors, categories, physical copies and members;
  issue and return books; process reservations; and manage fines.
- **User:** search the catalogue, reserve books, view personal borrowing,
  reservation and fine records, and update permitted profile details.
- **Authentication and tracking:** Django sessions, role groups, server-side
  access checks, page visit counts and a last-visit cookie.
- **Uploads:** member ID cards and profile photos are stored under `media/`
  and validated by type, content and file size.
- **Live availability:** authenticated clients can request
  `/api/books/<book_id>/availability/`; the catalogue uses Fetch to refresh
  available-copy counts without reloading.

## Database design

The circulation schema is described in [docs/database_design.md](docs/database_design.md),
[docs/relational_schema.md](docs/relational_schema.md), and
[docs/er_diagram.md](docs/er_diagram.md). The SQL demonstration is
[database/sql_queries.sql](database/sql_queries.sql).

The application models live in `djangoapp/models.py`. Migrations `0001` to
`0003` are retained; migrations `0004` and `0005` add circulation tables and
constraints without rebuilding the existing member table. The current
borrowing period and fine rate are configured in `djangosite/settings.py` as
`LIBRARY_BORROWING_DAYS` and `LIBRARY_FINE_DAILY_RATE`.

## Screenshots checklist

- Landing page and responsive navigation.
- Login, signup and both role dashboards.
- Book search, book detail and live availability count.
- Admin book, author, category and physical-copy forms.
- Member listing and member registration/edit forms with uploads.
- Loan issue, return, overdue fine and reservation processing.
- User personal details, borrowing history, reservations and fines.
- Validation messages, empty states and the access-denied page.

## Development notes

- Use POST requests and CSRF tokens for state-changing browser actions.
- Keep uploaded files and the SQLite database backed up separately.
- The supplied `db.sqlite3` is development data. Do not publish real member
  personal data, upload files, credentials or secret keys in a public repo.
- Configure environment-specific secrets, debug mode and allowed hosts before
  any deployment.

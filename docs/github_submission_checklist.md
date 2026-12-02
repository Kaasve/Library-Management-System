# GitHub submission checklist

## Keep in the repository

- Django source, templates, static CSS/JavaScript, and the checked-in image
  asset used by the site.
- All migrations, including the original migrations and `0004`–`0006`.
- `requirements.txt`, `README.md`, SQL demonstration and database design
  documents.
- `djangoapp/tests.py` and any other project-owned tests.

## Keep out of the repository

- `db.sqlite3`, the historical backup, and generated database backups.
- `media/`, which contains member ID cards and profile photos.
- `djangoproject/`, `.venv/`, other virtual environments, and Python caches.
- `.env` files, deployment credentials, real account passwords and private
  member data.
- The external `Microsoft/` PowerShell cache directory.

These exclusions are covered by the root `.gitignore`. Keep database backups
outside GitHub and in a private, backed-up location.

## Suggested commit sequence

1. `Preserve member schema and add normalized circulation models`
2. `Add validated library forms and role-protected workflows`
3. `Build responsive library frontend and live availability fetch`
4. `Document schema, setup and SQL demonstrations`
5. `Add circulation workflow regression tests`

Review `git status` and inspect staged file names before every commit. Confirm
that no SQLite file, upload, virtual environment, credential, or local cache
is staged. This workspace currently has no `.git` directory configured, so
initialize or connect the intended repository separately before committing.

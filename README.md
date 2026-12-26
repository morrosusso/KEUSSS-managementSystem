# Kanifing East Senior Secondary School – School Portal (v0.0.1)

Django portal. Everything is managed from `/admin/`.

## Deploy on Render (fresh database)
1. Create a NEW Render PostgreSQL database; copy its Internal Database URL.
2. Web service: Build `./build.sh`, Start `gunicorn school_portal.wsgi`.
3. Env vars: SECRET_KEY, DEBUG=False, ALLOWED_HOSTS=.onrender.com, DATABASE_URL, SCHOOL_NAME,
   DJANGO_SUPERUSER_USERNAME, DJANGO_SUPERUSER_EMAIL, DJANGO_SUPERUSER_PASSWORD.
4. Deploy. `build.sh` migrates, creates the super admin and seeds classes/departments/subjects/groups.

## First steps in /admin/
- School settings: name, contact, theme, **Admissions open** toggle (+ optional dates).
- Add staff under Users (pick a Role – a permission group is attached automatically), then Staff profiles.
- Applications: open one, choose the class, set status Accepted, Save – the letter PDF downloads.

## Local
pip install -r requirements.txt; python manage.py migrate; python manage.py create_admin; python manage.py seed_school; python manage.py runserver
Tests: python manage.py test

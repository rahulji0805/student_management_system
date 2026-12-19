# Student Management & Attendance Tracking System

Django 5.2+/6.x web app with role-based access (HOD/Admin, Staff, Student): student/staff/course/subject/session
management, lecture attendance (take + retrospective update), student dashboards (Chart.js), feedback with admin
replies, self-service profile + avatar, low-attendance report, CSV export.

## Run locally (2 minutes)
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed            # demo data (DEBUG only)
python manage.py runserver
```
Demo logins (from `seed`): `hod@sms.com / admin123`, `staff@sms.com / staff123`, `student1@sms.com / student123`.
Run tests: `python manage.py test` (21 tests).

## Deploy

All config is via environment variables (`.env.example`). Production needs: `DEBUG=False`, `SECRET_KEY`,
`ALLOWED_HOSTS`, `DATABASE_URL` (Postgres).

### Option A: Render (free tier, easiest)
1. Push this folder to a GitHub repo (`db.sqlite3`, `media/`, `.env` are git-ignored).
2. Render dashboard: **New > Blueprint** > pick the repo. `render.yaml` creates the web service and Postgres DB.
3. When the first deploy is live, open the service **Shell** and create your admin:
   `python manage.py createsuperuser` (email + password; it becomes the HOD automatically).
4. Log in, then add courses, sessions, staff, subjects, and students from the HOD panel.

### Option B: Docker / any VPS
```bash
docker compose up --build        # app + Postgres at http://localhost:8000
docker compose exec web python manage.py createsuperuser
```
For a real server: build the image, set the env vars above, put it behind an HTTPS reverse proxy
(the app trusts `X-Forwarded-Proto`), and mount a persistent volume at `/app/media`.

### Notes
- **Profile pictures** are stored on disk (`MEDIA_ROOT`). On Render's free tier the disk is wiped on every
  deploy; attach a persistent disk and set `MEDIA_ROOT`, or move uploads to S3/Cloudinary later.
- Login throttling (5 failures per IP+email, 5-minute lockout) uses in-process cache, which is why gunicorn
  runs 1 worker with 4 threads. For multiple workers, switch `CACHES` to Redis/DB cache.
- reCAPTCHA is optional: set `RECAPTCHA_SITE_KEY` and `RECAPTCHA_SECRET_KEY` to enable it.
- Never run `seed` in production (it refuses unless `--force`).

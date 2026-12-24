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

### Option A: AWS EC2 (live deployment)
The app runs on an AWS EC2 instance with Docker Compose: Postgres, Django (Gunicorn) and Caddy, which
serves HTTPS with an automatic Let's Encrypt certificate.
1. Launch an EC2 instance (Ubuntu). In its security group allow ports 22, 80 and 443.
2. Point your domain's DNS A record at the instance's public IP (an Elastic IP keeps it fixed).
3. On the instance, install Docker, then:
   ```bash
   git clone https://github.com/rahulji0805/student_management_system && cd student_management_system
   cp .env.example .env        # set SECRET_KEY, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DOMAIN, POSTGRES_PASSWORD
   docker compose -f docker-compose.prod.yml up -d --build
   docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
   ```
4. Open `https://yourdomain.com` and log in as the HOD.
To update after a push: `git pull && docker compose -f docker-compose.prod.yml up -d --build`.

### Option B: Render (free tier)
1. Render dashboard: **New > Blueprint** > pick the repo. `render.yaml` creates the web service and Postgres DB.
2. When the first deploy is live, open the service **Shell** and run `python manage.py createsuperuser`.

### Option C: Docker locally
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

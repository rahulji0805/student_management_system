FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# collectstatic needs settings to import; a throwaway key is fine at build time only
RUN SECRET_KEY=build-only DEBUG=False python manage.py collectstatic --no-input \
 && useradd -m app && mkdir -p /app/media && chown -R app /app/media
USER app
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --no-input && gunicorn sms.wsgi --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --timeout 60 --access-logfile -"]

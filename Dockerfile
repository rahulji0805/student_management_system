FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chmod +x start.sh
# collectstatic needs settings to import; a throwaway key is fine at build time only
RUN SECRET_KEY=build-only DEBUG=False python manage.py collectstatic --no-input \
    && useradd -m app && mkdir -p /app/media && chown -R app /app/media
USER app
EXPOSE 8000
CMD ["./start.sh"]

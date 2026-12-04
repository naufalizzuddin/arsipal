FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HOME=/tmp

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Aset statis dikumpulkan saat build (nama ber-hash + gzip/brotli oleh WhiteNoise),
# sehingga container langsung siap tanpa langkah tambahan saat start.
RUN DJANGO_SECRET_KEY=build-only DJANGO_DEBUG=false python manage.py collectstatic --noinput \
    && mkdir -p /app/data /app/dokumen \
    && addgroup --system django \
    && adduser --system --ingroup django django \
    && chown -R django:django /app/data /app/dokumen

USER django
EXPOSE 8000

ENTRYPOINT ["python", "docker/entrypoint.py"]
CMD ["gunicorn", "arsip.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "120", "--access-logfile", "-"]

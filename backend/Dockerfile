FROM python:3.14-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN apk upgrade --no-cache

COPY requirements.txt requirements-runtime.txt ./

RUN python -m pip install --no-cache-dir -r requirements-runtime.txt \
    && python -m pip check \
    && python -m pip uninstall -y pip

RUN addgroup -g 10001 opsdesk \
    && adduser -D -u 10001 -G opsdesk opsdesk \
    && mkdir -p /app/instance/uploads \
    && chown -R opsdesk:opsdesk /app/instance

COPY app/ ./app/
COPY migrations/ ./migrations/
COPY certs/rds-ca.pem /app/certs/rds-ca.pem

USER 10001:10001

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--access-logfile", "-", "--error-logfile", "-", "app:create_app()"]
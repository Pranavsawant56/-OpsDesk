FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt requirements-runtime.txt ./

RUN python -m pip install --no-cache-dir -r requirements-runtime.txt \
    && python -m pip check \
    && python -m pip uninstall -y pip

RUN groupadd --gid 10001 opsdesk \
    && useradd --uid 10001 --gid 10001 opsdesk \
    && mkdir -p /app/instance/uploads \
    && chown -R opsdesk:opsdesk /app/instance

COPY app/ ./app/

COPY migrations/ ./migrations/

COPY certs/rds-ca.pem /app/certs/rds-ca.pem

USER opsdesk

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--access-logfile", "-", "--error-logfile", "-", "app:create_app()"]
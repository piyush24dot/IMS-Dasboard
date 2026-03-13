# --- Builder Stage ---
FROM python:3.10-alpine AS builder

WORKDIR /app

# Install build dependencies for psycopg2
RUN apk add --no-cache gcc musl-dev libffi-dev

# Install python dependencies into a local directory
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# --- Final Stage ---
FROM python:3.10-alpine

WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV DEBUG=False

# Copy python dependencies from builder
COPY --from=builder /install /usr/local

# Copy kubectl binary (pre-bundled from the build machine, not downloaded)
# NOTE: build-release.sh copies kubectl into the clean build dir
COPY kubectl /usr/local/bin/kubectl

# Copy project files
COPY . .

# Create db and logs directory for PVC mount point and application logging
RUN mkdir -p /app/db /app/logs

# Collect static files for Whitenoise
RUN python manage.py collectstatic --noinput 2>/dev/null || true

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -q --spider http://localhost:8000/healthz/ || exit 1

# Run migrations on startup, then start Gunicorn
CMD sh -c "python manage.py migrate --noinput 2>/dev/null; \
    gunicorn office_suite.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 3 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile -"

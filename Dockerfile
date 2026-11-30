FROM python:3.12-slim-bookworm

# Los secretos se inyectan en runtime, nunca como build args.
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Compiladores y herramientas de build
    gcc \
    g++ \
    make \
    cmake \
    pkg-config \
    # PostgreSQL
    postgresql-client \
    libpq-dev \
    # Pillow/imaging dependencies
    libjpeg-dev \
    libjpeg62-turbo \
    zlib1g-dev \
    libfreetype6-dev \
    liblcms2-dev \
    libopenjp2-7-dev \
    libtiff-dev \
    libwebp-dev \
    # Cairo dependencies (para pycairo)
    libcairo2-dev \
    libgirepository1.0-dev \
    # Python dev
    python3-dev \
    # Rust (si tienes paquetes que lo requieren)
    cargo \
    && rm -rf /var/lib/apt/lists/*

# Upgrade pip
RUN pip install --upgrade pip setuptools wheel

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Supercronic: cron para contenedores (scheduler de muestreos automáticos).
# Se verifica el checksum para evitar ejecutar un binario alterado.
ADD https://github.com/aptible/supercronic/releases/download/v0.2.33/supercronic-linux-amd64 /usr/local/bin/supercronic
RUN echo "feefa310da569c81b99e1027b86b27b51e6ee9ab647747b49099645120cfc671  /usr/local/bin/supercronic" \
    | sha256sum -c - \
    && chmod +x /usr/local/bin/supercronic

# Copy application code
COPY . .

# Ejecutar como usuario sin privilegios
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/staticfiles \
    && chown -R appuser:appuser /app
USER appuser

# Migraciones, estáticos y servidor web en runtime (los secretos ya están disponibles)
CMD python manage.py collectstatic --noinput && \
    python manage.py migrate && \
    gunicorn luka.wsgi:application --bind 0.0.0.0:8000 \
    --workers 1 --threads 8 --worker-class gthread

# syntax=docker/dockerfile:1

# ---- 1. Asama: bagimliliklari izole bir sanal ortama kur ----
FROM python:3.14-slim AS builder

WORKDIR /build
COPY app/requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt \
    # pip calisma aninda gerekmez; kendi gomulu (vendored) kutuphaneleriyle
    # birlikte imajdan cikarilir (Trivy bulgulari: urllib3, msgpack...)
    && /opt/venv/bin/pip uninstall --yes pip

# ---- 2. Asama: calisma imaji ----
FROM python:3.14-slim

# Isletim sistemi guvenlik yamalari + /api/ping icin ping komutu.
# Sistem pip'i (ve ensurepip ile gelen pip paketi) de kaldirilir: calisma
# aninda paket kurulumuna gerek yok, saldiri yuzeyi kuculur.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.*/ensurepip

# Guvenlik: sabit UID/GID ile root olmayan kullanici
RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --no-create-home appuser

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
# Sadece uretim kodu (app/vulnerable .dockerignore ile disarida)
COPY app/__init__.py app/__init__.py
COPY app/secure/ app/secure/

# Kalici veritabani icin veri dizini (volume mount noktasi)
RUN mkdir -p /app/data && chown 10001:10001 /app/data

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/app.db

# Guvenlik: root olmayan kullaniciya gec
USER 10001:10001

EXPOSE 5000

# Saglik kontrolu (exec formu: shell gerektirmez)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/', timeout=3)"]

# Uretim WSGI sunucusu (Flask'in gelistirme sunucusu yerine)
# --no-control-socket: gunicorn 27+ calisma aninda yonetim soketi acar; gerek
# yok (saldiri yuzeyi) ve ev dizini olmayan kullanicida hata uretir.
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--no-control-socket", "--access-logfile", "-", "app.secure.app:create_app()"]

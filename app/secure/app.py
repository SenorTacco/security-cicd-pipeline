"""
app.py - Guvenli Flask API
==========================
Zafiyetli surumdeki (app/vulnerable) tum aciklar giderilmis uretim versiyonu.

Uretimde gunicorn ile calistirilir:
    gunicorn "app.secure.app:create_app()"
Lokal gelistirme icin (repo kokunden):
    python -m app.secure.app
"""
import ipaddress
import logging
import os
import re
import socket
import subprocess

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from .config import load_config
from .database import get_user_secure, init_db

logger = logging.getLogger(__name__)

# Kullanici adi: sadece harf, rakam, alt cizgi; 1-32 karakter.
# fullmatch kullanilir: "^...$" deseni sondaki "\n" karakterini kabul eder.
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{1,32}")

# Host: IP veya alan adi. Ilk ve son karakter alfanumerik olmali; boylece
# "-c" gibi degerler ping'e komut satiri bayragi olarak gecemez
# (argument injection). Toplam uzunluk DNS siniri olan 253 karakter.
HOST_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.\-]{0,251}[A-Za-z0-9])?")

PING_TIMEOUT_SECONDS = 5

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class TargetError(ValueError):
    """Ping hedefi gecersiz veya izin verilmeyen bir adrese cozuldu."""

    def __init__(self, message, status_code):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def resolve_public_ip(host):
    """
    Host'u IP adresine cozer ve sadece genel (public) adreslere izin verir.

    Loopback, ozel ag (10/8, 192.168/16...), link-local (169.254/16 - bulut
    metadata servisi dahil), multicast ve rezerve adresler reddedilir; boylece
    endpoint ic agi taramak icin (SSRF / ag kesfi) kullanilamaz.
    Ping, burada dogrulanan IP'ye atilir; isim ikinci kez cozulmedigi icin
    DNS rebinding ile dogrulama atlatilamaz.
    """
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError):
        raise TargetError("Host cozumlenemedi", 400) from None

    addresses = []
    for info in infos:
        # IPv6 scope id'yi (fe80::1%eth0) at
        addr = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not addr.is_global or addr.is_multicast:
            raise TargetError("Bu hedefe izin verilmiyor", 403)
        addresses.append(addr)

    if not addresses:
        raise TargetError("Host cozumlenemedi", 400)
    # IPv4 tercih et (ping ciktisi ve ag destegi acisindan daha yaygin)
    addresses.sort(key=lambda a: a.version)
    return str(addresses[0])


def _json_error(message, status_code):
    return jsonify({"error": message}), status_code


def register_routes(app):
    @app.get("/")
    def index():
        """Ana sayfa - API durum kontrolu"""
        return jsonify({"status": "running", "message": "Secure API v1.0"})

    @app.get("/api/user")
    def get_user():
        """Parametrik sorgu ile guvenli kullanici arama"""
        username = request.args.get("username", "")
        if not USERNAME_PATTERN.fullmatch(username):
            # %r: girdideki satir sonlari kacislanir (log injection engellenir)
            logger.warning("Gecersiz kullanici adi denemesi: %r", username[:64])
            return _json_error("Gecersiz kullanici adi formati", 400)
        users = get_user_secure(app.config["DATABASE_PATH"], username)
        return jsonify({"users": users})

    @app.post("/api/ping")
    def ping():
        """DUZELTILDI: Tip + format dogrulama, SSRF engeli, shell=False"""
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return _json_error("Govde {\"host\": \"...\"} seklinde JSON olmali", 400)

        host = data.get("host")
        if not isinstance(host, str) or not HOST_PATTERN.fullmatch(host):
            logger.warning("Gecersiz host denemesi: %r", str(host)[:64])
            return _json_error("Gecersiz host formati", 400)

        try:
            target_ip = resolve_public_ip(host)
        except TargetError as exc:
            logger.warning("Reddedilen ping hedefi %r: %s", host, exc.message)
            return _json_error(exc.message, exc.status_code)

        try:
            result = subprocess.run(
                ["ping", "-c", "1", "-W", "2", target_ip],
                capture_output=True, text=True, timeout=PING_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return _json_error("Zaman asimi", 504)
        except FileNotFoundError:
            logger.error("ping komutu bu sistemde bulunamadi")
            return _json_error("ping komutu kullanilamiyor", 503)

        if result.returncode != 0:
            return jsonify({
                "error": "Host yanit vermedi",
                "target": target_ip,
                "result": result.stdout,
            }), 502
        return jsonify({"target": target_ip, "result": result.stdout})

    # DUZELTILDI: /api/debug endpoint'i tamamen kaldirildi


def register_error_handlers(app):
    @app.errorhandler(HTTPException)
    def handle_http_error(exc):
        """404/405/413/415 vb. hatalar HTML yerine JSON doner."""
        return _json_error(exc.name, exc.code)

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc):
        """Beklenmeyen hatalarda ic detaylar (stack trace) disari sizmaz."""
        logger.exception("Beklenmeyen hata")
        return _json_error("Sunucu hatasi", 500)


def register_security_headers(app):
    @app.after_request
    def add_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response


def create_app(config_overrides=None):
    """
    Uygulama fabrikasi. Yapilandirma ortam degiskenlerinden okunur;
    config_overrides testlerde belirli degerleri ezmek icin kullanilir.
    """
    # Loglama yapilandirilmamissa (or. gunicorn altinda) INFO seviyesini ac
    logging.basicConfig(level=logging.INFO)

    app = Flask(__name__)
    app.config.update(load_config())
    if config_overrides:
        app.config.update(config_overrides)

    register_routes(app)
    register_error_handlers(app)
    register_security_headers(app)

    init_db(app.config["DATABASE_PATH"])
    return app


if __name__ == "__main__":
    # Sadece lokal gelistirme icin; uretimde gunicorn kullanilir (Dockerfile).
    application = create_app()
    application.run(
        host=os.environ.get("FLASK_HOST", "127.0.0.1"),
        port=int(os.environ.get("FLASK_PORT", "5000")),
        debug=application.config["DEBUG"],
    )

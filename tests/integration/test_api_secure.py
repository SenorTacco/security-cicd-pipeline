"""Guvenli API'nin normal kullanim ve hata senaryolarini test et."""
import logging
import subprocess

import pytest

PUBLIC_IP = "93.184.215.14"


# ---------- Genel ----------

def test_index_returns_200(secure_client):
    """Ana sayfa 200 donmeli"""
    response = secure_client.get("/")
    assert response.status_code == 200
    assert response.get_json() == {"status": "running", "message": "Secure API v1.0"}


@pytest.mark.parametrize("header,value", [
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"),
    ("Referrer-Policy", "no-referrer"),
    ("Cache-Control", "no-store"),
])
def test_security_headers(secure_client, header, value):
    """Her yanitta guvenlik basliklari bulunmali"""
    response = secure_client.get("/")
    assert response.headers.get(header) == value


def test_security_headers_on_error_response(secure_client):
    response = secure_client.get("/does-not-exist")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"


def test_404_is_json(secure_client):
    response = secure_client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Not Found"}


def test_405_is_json(secure_client):
    response = secure_client.get("/api/ping")
    assert response.status_code == 405
    assert response.is_json


def test_request_body_size_limited(secure_client):
    """MAX_CONTENT_LENGTH asilirsa 413 + JSON"""
    response = secure_client.post("/api/ping", data="x" * 20_000,
                                  content_type="application/json")
    assert response.status_code == 413
    assert response.is_json


def test_unexpected_error_does_not_leak_details(secure_client, monkeypatch):
    """Beklenmeyen hatada stack trace / ic detay disari sizmamali"""
    def boom(*args, **kwargs):
        raise RuntimeError("ic detay: /app/data/app.db")
    monkeypatch.setattr("app.secure.app.get_user_secure", boom)

    response = secure_client.get("/api/user?username=admin")
    assert response.status_code == 500
    assert response.get_json() == {"error": "Sunucu hatasi"}
    assert b"ic detay" not in response.data


# ---------- /api/user ----------

def test_valid_user_query_returns_named_fields(secure_client):
    """Kullanicilar alan adlariyla (dict) donmeli; hassas alan icermemeli"""
    response = secure_client.get("/api/user?username=admin")
    assert response.status_code == 200
    assert response.get_json() == {
        "users": [{"id": 1, "username": "admin", "email": "admin@example.com"}]
    }


def test_unknown_user_returns_empty_list(secure_client):
    response = secure_client.get("/api/user?username=nobody")
    assert response.status_code == 200
    assert response.get_json() == {"users": []}


@pytest.mark.parametrize("username", [
    "",
    "<script>alert(1)</script>",
    "admin\n",          # "$" regex'i sondaki \n'i kabul ederdi
    "a" * 33,           # uzunluk siniri
    "admin; DROP TABLE users",
])
def test_invalid_username_rejected(secure_client, username):
    response = secure_client.get("/api/user", query_string={"username": username})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Gecersiz kullanici adi formati"}


def test_invalid_input_is_logged_escaped(secure_client, caplog):
    """Log injection: girdideki satir sonu loga ham olarak yazilmamali"""
    with caplog.at_level(logging.WARNING, logger="app.secure.app"):
        secure_client.get("/api/user", query_string={"username": "x\nSAHTE LOG SATIRI"})
    assert caplog.records
    assert all("\n" not in record.getMessage() for record in caplog.records)


# ---------- /api/ping: girdi dogrulama ----------

@pytest.mark.parametrize("kwargs", [
    {"data": "null", "content_type": "application/json"},
    {"json": ["localhost"]},
    {"json": {"host": 123}},
    {"json": {"host": None}},
    {"json": {}},
    {"data": "host=localhost"},                       # JSON degil
    {"data": "{bozuk", "content_type": "application/json"},
])
def test_ping_rejects_malformed_body(secure_client, kwargs):
    response = secure_client.post("/api/ping", **kwargs)
    assert response.status_code == 400
    assert response.is_json


@pytest.mark.parametrize("host", [
    "-c",                       # bayrak enjeksiyonu
    "localhost\n",              # sondaki satir sonu
    "example.com-",             # alfanumerik olmayan son karakter
    "a" * 254,                  # DNS uzunluk siniri
    "google.com; cat /etc/passwd",
    "$(id)",
])
def test_ping_rejects_invalid_host(secure_client, host):
    response = secure_client.post("/api/ping", json={"host": host})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Gecersiz host formati"}


def test_ping_unresolvable_host(secure_client, fake_dns):
    fake_dns({})
    response = secure_client.post("/api/ping", json={"host": "nonexistent.invalid"})
    assert response.status_code == 400
    assert response.get_json() == {"error": "Host cozumlenemedi"}


# ---------- /api/ping: SSRF / ic ag engeli ----------

@pytest.mark.parametrize("host", [
    "127.0.0.1", "localhost", "10.0.0.1", "172.16.5.4", "192.168.1.1",
    "169.254.169.254",          # bulut metadata servisi
    "100.64.0.1",               # carrier-grade NAT
    "0.0.0.0", "224.0.0.1", "255.255.255.255",
])
def test_ping_blocks_non_public_targets(secure_client, fake_ping, host):
    """Gercek cozumleyiciyle: IP literal'leri ve localhost ag gerektirmez"""
    ping = fake_ping()
    response = secure_client.post("/api/ping", json={"host": host})
    assert response.status_code == 403
    assert response.get_json() == {"error": "Bu hedefe izin verilmiyor"}
    assert ping.calls == [], "Yasakli hedefe ping atilmamali"


@pytest.mark.parametrize("addresses", [
    ["10.1.2.3"],
    ["::1"],
    ["fe80::1%eth0"],
    [PUBLIC_IP, "127.0.0.1"],   # adreslerden biri bile ic agdaysa reddet
])
def test_ping_blocks_names_resolving_to_internal(secure_client, fake_dns, fake_ping, addresses):
    fake_dns({"internal.example.com": addresses})
    ping = fake_ping()
    response = secure_client.post("/api/ping", json={"host": "internal.example.com"})
    assert response.status_code == 403
    assert ping.calls == []


# ---------- /api/ping: calisma ----------

def test_ping_success_uses_resolved_ip_without_shell(secure_client, fake_dns, fake_ping):
    """Ping, dogrulanan IP'ye liste argumanlariyla (shell'siz) atilmali"""
    fake_dns({"example.com": ["2606:2800:21f:cb07:6820:80da:af6b:8b2c", PUBLIC_IP]})
    ping = fake_ping(stdout="64 bytes from 93.184.215.14")

    response = secure_client.post("/api/ping", json={"host": "example.com"})

    assert response.status_code == 200
    assert response.get_json() == {"target": PUBLIC_IP, "result": "64 bytes from 93.184.215.14"}
    (args, kwargs), = ping.calls
    assert args == ["ping", "-c", "1", "-W", "2", PUBLIC_IP]  # IPv4 tercih edilir
    assert "shell" not in kwargs
    assert kwargs["timeout"] == 5


def test_ping_failure_is_not_reported_as_success(secure_client, fake_dns, fake_ping):
    fake_dns({"example.com": [PUBLIC_IP]})
    fake_ping(returncode=1, stdout="1 packets transmitted, 0 received")
    response = secure_client.post("/api/ping", json={"host": "example.com"})
    assert response.status_code == 502
    assert response.get_json()["error"] == "Host yanit vermedi"


def test_ping_timeout(secure_client, fake_dns, fake_ping):
    fake_dns({"example.com": [PUBLIC_IP]})
    fake_ping(exc=subprocess.TimeoutExpired(cmd="ping", timeout=5))
    response = secure_client.post("/api/ping", json={"host": "example.com"})
    assert response.status_code == 504
    assert response.get_json() == {"error": "Zaman asimi"}


def test_ping_binary_missing(secure_client, fake_dns, fake_ping):
    fake_dns({"example.com": [PUBLIC_IP]})
    fake_ping(exc=FileNotFoundError("ping"))
    response = secure_client.post("/api/ping", json={"host": "example.com"})
    assert response.status_code == 503


def test_secure_api_version(secure_client):
    """Guvenli API versiyonu dogru olmali"""
    data = secure_client.get("/").get_json()
    assert "Secure" in data["message"]

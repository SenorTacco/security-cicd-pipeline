"""
Zafiyetli endpoint'lere gercek saldiri senaryolari uygula.
Zafiyetli versiyonda saldiri BASARILI olmali.
Guvenli versiyonda saldiri ENGELLENMELI.
"""


def test_sql_injection_works_on_vulnerable(vulnerable_client):
    """Zafiyetli API'da SQL Injection calismali (demo amacli)"""
    response = vulnerable_client.get("/api/user?username=' OR '1'='1")
    data = response.get_json()
    # Tum kullanicilar donmeli (injection basarili)
    assert len(data["users"]) > 1, "SQL Injection calismadi (zafiyetli kodda calismalidir)"


def test_debug_endpoint_leaks_secret_on_vulnerable(vulnerable_client):
    """Zafiyetli API'da /api/debug gizli anahtari sizdirmali (demo amacli)"""
    data = vulnerable_client.get("/api/debug").get_json()
    assert data["secret_key"].startswith("sk-")


def test_sql_injection_blocked_on_secure(secure_client):
    """Guvenli API'da SQL Injection ENGELLENMELI"""
    response = secure_client.get("/api/user?username=' OR '1'='1")
    assert response.status_code == 400, "SQL Injection engellenmedi!"


def test_command_injection_blocked_on_secure(secure_client, fake_ping):
    """Guvenli API'da Command Injection ENGELLENMELI"""
    ping = fake_ping()
    response = secure_client.post("/api/ping",
                                  json={"host": "google.com; cat /etc/passwd"})
    assert response.status_code == 400, "Command Injection engellenmedi!"
    assert ping.calls == []


def test_ssrf_to_cloud_metadata_blocked_on_secure(secure_client, fake_ping):
    """Guvenli API'da bulut metadata servisine erisim ENGELLENMELI"""
    ping = fake_ping()
    response = secure_client.post("/api/ping", json={"host": "169.254.169.254"})
    assert response.status_code == 403
    assert ping.calls == []


def test_debug_endpoint_removed_on_secure(secure_client):
    """Guvenli API'da /api/debug endpoint'i OLMAMALI"""
    response = secure_client.get("/api/debug")
    assert response.status_code == 404, "/api/debug hala erisilebilir!"


def test_secret_key_not_exposed_on_secure(secure_client):
    """Guvenli API'nin hicbir yaniti gizli anahtari icermemeli"""
    for path in ("/", "/api/user?username=admin", "/api/debug", "/nope"):
        assert b"test-secret-key" not in secure_client.get(path).data

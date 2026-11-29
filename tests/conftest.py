"""
Pytest fixture'lari.

Her test kendi gecici dizininde, kendi veritabaniyla calisir; ortam
degiskenleri monkeypatch ile ayarlanir ve test bitince otomatik geri alinir.
"""
import socket

import pytest

TEST_SECRET_KEY = "test-secret-key-not-for-production"


@pytest.fixture
def secure_app(tmp_path, monkeypatch):
    """Guvenli uygulama: gecici veritabani + test yapilandirmasi."""
    monkeypatch.setenv("API_SECRET_KEY", TEST_SECRET_KEY)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "data" / "app.db"))
    monkeypatch.delenv("DEBUG_MODE", raising=False)

    from app.secure.app import create_app

    return create_app({"TESTING": True})


@pytest.fixture
def secure_client(secure_app):
    """Guvenli uygulamanin test client'i"""
    with secure_app.test_client() as client:
        yield client


@pytest.fixture
def vulnerable_client(tmp_path, monkeypatch):
    """Zafiyetli uygulamanin test client'i (veritabani gecici dizinde)."""
    # Zafiyetli surum app.db'yi calisma dizinine yazar
    monkeypatch.chdir(tmp_path)

    from app.vulnerable import app as vuln_app
    from app.vulnerable import database as vuln_db

    vuln_db.init_db()
    vuln_app.app.config["TESTING"] = True
    with vuln_app.app.test_client() as client:
        yield client


@pytest.fixture
def fake_dns(monkeypatch):
    """
    DNS cozumlemesini sahte bir tabloyla degistirir; testler ag erisimine
    bagli kalmaz. Kullanim: fake_dns({"example.com": ["93.184.215.14"]})
    """
    def install(table):
        def getaddrinfo(host, port, *args, **kwargs):
            if host not in table:
                raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
            return [
                (socket.AF_INET6 if ":" in ip else socket.AF_INET,
                 socket.SOCK_STREAM, 6, "", (ip, 0))
                for ip in table[host]
            ]
        monkeypatch.setattr("app.secure.app.socket.getaddrinfo", getaddrinfo)
    return install


class FakePing:
    """subprocess.run yerine gecer; cagrilari kaydeder."""

    def __init__(self, returncode=0, stdout="1 packets transmitted, 1 received", exc=None):
        self.returncode = returncode
        self.stdout = stdout
        self.exc = exc
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))
        if self.exc:
            raise self.exc
        return type("Completed", (), {"returncode": self.returncode, "stdout": self.stdout})()


@pytest.fixture
def fake_ping(monkeypatch):
    """Ping komutunu sahte bir uygulamayla degistirir."""
    def install(**kwargs):
        fake = FakePing(**kwargs)
        monkeypatch.setattr("app.secure.app.subprocess.run", fake)
        return fake
    return install

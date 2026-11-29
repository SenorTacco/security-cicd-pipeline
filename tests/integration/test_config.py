"""Guvenli uygulamanin yapilandirma (fail-closed) davranisini test et."""
import pytest

from app.secure.config import MAX_CONTENT_LENGTH, ConfigError, load_config


def test_missing_secret_key_fails_closed():
    """API_SECRET_KEY yoksa sessiz bir yedek degerle calisilmamali"""
    with pytest.raises(ConfigError, match="API_SECRET_KEY"):
        load_config({})


@pytest.mark.parametrize("value", ["", "   "])
def test_blank_secret_key_rejected(value):
    with pytest.raises(ConfigError):
        load_config({"API_SECRET_KEY": value})


def test_placeholder_secret_key_rejected():
    """.env.example'daki yer tutucu deger kabul edilmemeli"""
    with pytest.raises(ConfigError, match="yer tutucu"):
        load_config({"API_SECRET_KEY": "your-flask-secret-key-here"})


def test_defaults():
    config = load_config({"API_SECRET_KEY": "s3cret-value"})
    assert config["SECRET_KEY"] == "s3cret-value"
    assert config["DATABASE_PATH"] == "app.db"
    assert config["DEBUG"] is False
    assert config["MAX_CONTENT_LENGTH"] == MAX_CONTENT_LENGTH


@pytest.mark.parametrize("raw,expected", [
    ("true", True), ("TRUE", True), (" true ", True),
    ("false", False), ("1", False), ("yes", False),
])
def test_debug_mode_parsing(raw, expected):
    config = load_config({"API_SECRET_KEY": "x", "DEBUG_MODE": raw})
    assert config["DEBUG"] is expected


def test_create_app_refuses_to_start_without_secret(monkeypatch, tmp_path):
    monkeypatch.delenv("API_SECRET_KEY", raising=False)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "app.db"))
    from app.secure.app import create_app

    with pytest.raises(ConfigError):
        create_app()
    assert not (tmp_path / "app.db").exists()


def test_create_app_reads_environment(secure_app, tmp_path):
    assert secure_app.config["SECRET_KEY"] == "test-secret-key-not-for-production"
    assert secure_app.config["DATABASE_PATH"] == str(tmp_path / "data" / "app.db")
    assert secure_app.config["DEBUG"] is False

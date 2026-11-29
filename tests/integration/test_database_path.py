"""Veritabani katmani ve DATABASE_PATH yapilandirmasini test et."""
from app.secure.database import PUBLIC_USER_FIELDS, get_user_secure, init_db


def test_database_path_env_is_respected(secure_app, tmp_path):
    """DATABASE_PATH verildiginde veritabani o yolda (alt dizinle) olusmali"""
    assert (tmp_path / "data" / "app.db").exists()


def test_database_path_defaults_to_local_file(tmp_path, monkeypatch):
    """DATABASE_PATH verilmezse calisma dizininde app.db olusmali"""
    monkeypatch.chdir(tmp_path)
    init_db("app.db")
    assert (tmp_path / "app.db").exists()


def test_get_user_returns_only_public_fields(tmp_path):
    db = str(tmp_path / "app.db")
    init_db(db)
    users = get_user_secure(db, "admin")
    assert users == [{"id": 1, "username": "admin", "email": "admin@example.com"}]
    assert "password_hash" not in PUBLIC_USER_FIELDS


def test_init_db_is_idempotent(tmp_path):
    """Uygulama her basladiginda init_db calisir; kayitlar cogalmamali"""
    db = str(tmp_path / "app.db")
    init_db(db)
    init_db(db)
    assert len(get_user_secure(db, "admin")) == 1


def test_sql_injection_payload_is_treated_as_data(tmp_path):
    """Katman seviyesinde de parametrik sorgu: payload sadece veri olarak islenir"""
    db = str(tmp_path / "app.db")
    init_db(db)
    assert get_user_secure(db, "' OR '1'='1") == []

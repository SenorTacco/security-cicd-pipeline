"""
database.py - Guvenli veritabani katmani
========================================
Tum sorgular parametrik calisir; kullanici girdisi asla SQL metnine eklenmez.
"""
import logging
import os
import sqlite3
from contextlib import closing

logger = logging.getLogger(__name__)

# Disariya donen kullanici alanlari. Hassas sutunlar (password_hash) bilincli
# olarak listede yok; yeni bir alan eklemek icin buraya acikca yazilmali.
PUBLIC_USER_FIELDS = ("id", "username", "email")


def get_connection(db_path):
    """Verilen veritabani dosyasina baglanti ac (satirlar isimle erisilebilir)."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path):
    """Veritabanini ve ornek tabloyu olustur."""
    # Veritabani dosyasinin dizini yoksa olustur (or. volume mount noktasi)
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)

    with closing(get_connection(db_path)) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                email TEXT NOT NULL,
                password_hash TEXT NOT NULL
            )
        """)
        # Ornek kullanicilar (demo verisi; gercek sistemde sifreler
        # bcrypt/argon2 gibi bir algoritmayla hash'lenmelidir)
        conn.executemany(
            "INSERT OR IGNORE INTO users (id, username, email, password_hash) "
            "VALUES (?, ?, ?, ?)",
            [
                (1, "admin", "admin@example.com", "hashed_admin123"),
                (2, "user1", "user1@example.com", "hashed_pass456"),
            ],
        )
    logger.info("Veritabani hazir: %s", db_path)


def get_user_secure(db_path, username):
    """
    DUZELTILDI: Parametrik sorgu - SQL Injection imkansiz.
    Sonuc, sadece PUBLIC_USER_FIELDS alanlarini iceren dict listesidir.
    """
    with closing(get_connection(db_path)) as conn:
        rows = conn.execute(
            "SELECT id, username, email FROM users WHERE username = ?",
            (username,),
        ).fetchall()
    return [{field: row[field] for field in PUBLIC_USER_FIELDS} for row in rows]

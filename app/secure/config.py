"""
config.py - Guvenli uygulama yapilandirmasi
===========================================
Tum hassas degerler ortam degiskenlerinden okunur. Zorunlu bir deger
eksikse uygulama sessizce varsayilan bir degerle calismak yerine
baslatilirken hata verir (fail-closed).
"""
import os

from dotenv import load_dotenv

# .env dosyasindan degiskenleri yukle (varsa)
load_dotenv()

# .env.example'daki yer tutucu; bu degerle uretimde calisilmamali
_PLACEHOLDER_SECRETS = {"your-flask-secret-key-here"}

# Istek govdesi icin ust sinir (bayt) - buyuk govdeli DoS denemelerini keser
MAX_CONTENT_LENGTH = 16 * 1024


class ConfigError(RuntimeError):
    """Zorunlu yapilandirma eksik veya gecersiz oldugunda firlatilir."""


def load_config(environ=None):
    """
    Ortam degiskenlerinden Flask yapilandirmasini olustur.

    DUZELTILDI: API_SECRET_KEY icin sabit bir yedek (fallback) deger yok;
    tanimli degilse uygulama hic baslamaz.
    """
    env = os.environ if environ is None else environ

    secret_key = env.get("API_SECRET_KEY", "").strip()
    if not secret_key:
        raise ConfigError(
            "API_SECRET_KEY ortam degiskeni tanimli olmali "
            "(ornek icin .env.example dosyasina bakin)."
        )
    if secret_key in _PLACEHOLDER_SECRETS:
        raise ConfigError(
            "API_SECRET_KEY hala .env.example'daki yer tutucu degerde; "
            "rastgele ve gizli bir deger girin."
        )

    return {
        "SECRET_KEY": secret_key,
        # Docker'da kalici depolama icin volume'e bagli bir dizin verilmelidir
        # (or. /app/data/app.db). Varsayilan deger lokal gelistirme icindir.
        "DATABASE_PATH": env.get("DATABASE_PATH", "app.db"),
        # DUZELTILDI: Uretimde debug varsayilan olarak kapali
        "DEBUG": env.get("DEBUG_MODE", "false").strip().lower() == "true",
        "MAX_CONTENT_LENGTH": MAX_CONTENT_LENGTH,
        # Yanitlarda JSON anahtar sirasini koru (okunabilirlik)
        "JSON_SORT_KEYS": False,
    }

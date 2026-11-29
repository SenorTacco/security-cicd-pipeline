# Semgrep kural testi: semgrep --test --config semgrep/custom/ semgrep/tests/
# Asagidaki tum credential'lar SAHTEDIR (test verisi).
import os

import requests

# ruleid: custom-hardcoded-aws-key, custom-hardcoded-known-token, custom-hardcoded-password
AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"
# ruleid: custom-hardcoded-aws-key, custom-hardcoded-password
AWS_SECRET_ACCESS_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"

# ruleid: custom-hardcoded-known-token, custom-hardcoded-password
GITHUB_TOKEN = "ghp_aaaaBBBBccccDDDDeeeeFFFFggggHHHHiiii"
# ruleid: custom-hardcoded-known-token
FALLBACK = "sk-test0000fake0000value0000"
# ruleid: custom-hardcoded-known-token
SLACK = "xoxb-000000000000-fakefakefake"

# ruleid: custom-hardcoded-credential-url
DB_URL = "postgresql://admin:NotARealPassword1@db.internal:5432/prod"

# ruleid: custom-hardcoded-credential-argument
SETTINGS = {"api_key": "a8f5f167f44f4964e6c998dee827110c"}


def connect(lib):
    # ruleid: custom-hardcoded-credential-argument
    return lib.connect(host="db", user="root", password="NotARealPassword1")


def call_api():
    # ruleid: custom-hardcoded-credential-argument
    return requests.get("https://api.example.com", auth=("admin", "NotARealPassword1"), timeout=5)


# ruleid: custom-hardcoded-password
DATABASE_PASSWORD = "super_secret_password_123"


def configure_flask(app):
    # ruleid: custom-flask-hardcoded-secret-key, custom-hardcoded-password
    app.config["SECRET_KEY"] = "changeme"
    # ruleid: custom-flask-hardcoded-secret-key, custom-hardcoded-password
    app.secret_key = "changeme"
    # ruleid: custom-flask-hardcoded-secret-key
    app.config.update(SECRET_KEY="changeme", DEBUG=False)
    # ok: custom-flask-hardcoded-secret-key
    app.config["SECRET_KEY"] = os.environ["API_SECRET_KEY"]

# ok: custom-hardcoded-aws-key, custom-hardcoded-known-token, custom-hardcoded-password
AWS_ACCESS_KEY_ID_FROM_ENV = os.environ.get("AWS_ACCESS_KEY_ID")
# ok: custom-hardcoded-credential-url
PUBLIC_URL = "https://example.com/path"
# ok: custom-hardcoded-credential-argument
EMPTY = {"password": ""}
# ok: custom-hardcoded-credential-argument
TOKEN_INFO = {"token_type": "Bearer"}


def connect_from_env(lib):
    # ok: custom-hardcoded-credential-argument
    return lib.connect(host="db", password=os.environ["DB_PASSWORD"])

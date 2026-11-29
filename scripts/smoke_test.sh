#!/usr/bin/env bash
# ============================================================
# smoke_test.sh - Docker imajini calistirip temel davranisi dogrular
# ============================================================
# Kullanim: bash scripts/smoke_test.sh <imaj> [host_port]
# CI'da Docker Build job'unda, imaj olusturulduktan sonra calisir.
set -euo pipefail

IMAGE="${1:?Kullanim: smoke_test.sh <imaj> [host_port]}"
PORT="${2:-5055}"
NAME="smoke-$$"
BASE="http://127.0.0.1:${PORT}"
FAILED=0
BODY="$(mktemp)"

cleanup() {
  if [ "$FAILED" -ne 0 ]; then
    echo "--- Konteyner loglari ---"
    docker logs "$NAME" 2>&1 | tail -50 || true
  fi
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  rm -f "$BODY"
}
trap cleanup EXIT

fail() { echo "BASARISIZ: $*"; FAILED=1; exit 1; }
pass() { echo "OK: $*"; }

# 1) Secret olmadan uygulama baslamamali (fail-closed)
if docker run --rm --entrypoint python "$IMAGE" -c \
    "from app.secure.app import create_app; create_app()" >/dev/null 2>&1; then
  fail "API_SECRET_KEY olmadan uygulama basladi"
fi
pass "API_SECRET_KEY olmadan uygulama baslamiyor"

# 2) Konteyneri baslat ve healthcheck'in 'healthy' olmasini bekle
docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:5000" \
  -e API_SECRET_KEY="smoke-test-$(date +%s)-$RANDOM" "$IMAGE" >/dev/null
for _ in $(seq 1 30); do
  status="$(docker inspect --format '{{.State.Health.Status}}' "$NAME" 2>/dev/null || echo yok)"
  [ "$status" = "healthy" ] && break
  [ "$status" = "unhealthy" ] && fail "healthcheck unhealthy"
  sleep 2
done
[ "$status" = "healthy" ] || fail "konteyner 60 sn icinde healthy olmadi (durum: $status)"
pass "healthcheck: healthy"

# 3) Konteyner root olmayan kullaniciyla calismali, kod dizini yazilamamali
uid="$(docker exec "$NAME" id -u)"
[ "$uid" != "0" ] || fail "konteyner root olarak calisiyor"
docker exec "$NAME" sh -c 'touch /app/app/secure/x 2>/dev/null' && fail "uygulama kodu yazilabilir"
docker exec "$NAME" sh -c 'command -v pip >/dev/null' && fail "imajda pip var"
pass "uid=$uid, kod dizini salt okunur, pip yok"

# 4) Endpoint'ler
expect() {  # expect <beklenen_kod> <aciklama> <curl argumanlari...>
  local want="$1" desc="$2"; shift 2
  local got
  got="$(curl -s -o "$BODY" -w '%{http_code}' "$@")"
  [ "$got" = "$want" ] || fail "$desc: HTTP $got (beklenen $want) - $(head -c 300 "$BODY")"
  pass "$desc: HTTP $got"
}
json=(-H 'Content-Type: application/json' -X POST)

expect 200 "ana sayfa"                       "$BASE/"
expect 200 "kullanici sorgusu"               "$BASE/api/user?username=admin"
grep -q '"username":"admin"' "$BODY" || fail "kullanici yaniti dict formatinda degil"
expect 400 "SQL injection engeli"            "$BASE/api/user?username=%27%20OR%20%271%27=%271"
expect 404 "/api/debug kaldirilmis"          "$BASE/api/debug"
grep -q '"error"' "$BODY" || fail "404 yaniti JSON degil"
expect 400 "bos/null govde"                  "${json[@]}" -d 'null' "$BASE/api/ping"
expect 400 "command injection engeli"        "${json[@]}" -d '{"host":"a.com; id"}' "$BASE/api/ping"
expect 403 "SSRF: bulut metadata IP'si"      "${json[@]}" -d '{"host":"169.254.169.254"}' "$BASE/api/ping"
expect 403 "SSRF: loopback"                  "${json[@]}" -d '{"host":"localhost"}' "$BASE/api/ping"

# 5) Guvenlik basliklari ve uretim sunucusu
headers="$(curl -sI "$BASE/")"
for h in "X-Content-Type-Options: nosniff" "X-Frame-Options: DENY" "Content-Security-Policy:"; do
  grep -qi "^$h" <<<"$headers" || fail "eksik baslik: $h"
done
grep -qi '^Server: Werkzeug' <<<"$headers" && fail "Flask gelistirme sunucusu (Werkzeug) calisiyor"
pass "guvenlik basliklari mevcut, uretim sunucusu (gunicorn) calisiyor"

# 6) Loglarda hata olmamali (or. gunicorn yapilandirma hatalari)
if docker logs "$NAME" 2>&1 | grep -E '\[(ERROR|CRITICAL)\]|Traceback'; then
  fail "konteyner loglarinda hata var"
fi
pass "konteyner loglarinda hata yok"

echo "Smoke test BASARILI"

#!/usr/bin/env bash
# Projenin tum akisini bastan sona gosterir
set -euo pipefail

cd "$(dirname "$0")/.."

echo "CI/CD Guvenlik Boru Hatti - DEMO"
echo "======================================"
echo ""

echo "[ADIM 1/5] Zafiyetli uygulama baslatiliyor (sadece 127.0.0.1)..."
# Zafiyetli uygulama debug=True ile calisir (Werkzeug debugger = uzaktan kod
# calistirma); bu yuzden asla 0.0.0.0'a bind edilmez.
VULN_HOST=127.0.0.1 python -m app.vulnerable.app &
APP_PID=$!
trap 'kill "$APP_PID" 2>/dev/null || true' EXIT
sleep 2

echo "[ADIM 2/5] Zafiyetli endpoint'ler test ediliyor..."
echo "  Normal sorgu:"
curl -s "http://127.0.0.1:5000/api/user?username=admin" | python -m json.tool
echo ""
echo "  SQL Injection denemesi:"
curl -s "http://127.0.0.1:5000/api/user?username=%27%20OR%20%271%27=%271" | python -m json.tool
echo ""

echo "[ADIM 3/5] Semgrep guvenlik taramasi..."
bash scripts/run_local_scan.sh || true

echo "[ADIM 4/5] Zafiyetli uygulama durduruluyor..."
kill "$APP_PID" 2>/dev/null || true

echo "[ADIM 5/5] Testler calistiriliyor..."
python -m pytest -v --tb=short

echo ""
echo "Demo tamamlandi!"
echo "Sonuc: Semgrep zafiyetleri yakaladi -> Pipeline durdurulur -> Bildirim gonderilir"

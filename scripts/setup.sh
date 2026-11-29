#!/usr/bin/env bash
# Projeyi sifirdan kurar: bagimliliklar ve .env dosyasi
set -euo pipefail  # Hata olursa dur

cd "$(dirname "$0")/.."

echo "Python bagimliliklari yukleniyor..."
python -m pip install -r app/requirements.txt -r requirements-dev.txt -r requirements-ci.txt

if [ ! -f .env ]; then
  echo ".env olusturuluyor (rastgele API_SECRET_KEY ile)..."
  secret="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
  sed "s|^API_SECRET_KEY=.*|API_SECRET_KEY=${secret}|" .env.example > .env
fi

echo "Kurulum tamamlandi!"
echo ""
echo "Simdi sunlari yapabilirsin (repo kokunden):"
echo "  1. Guvenli uygulamayi calistir:     python -m app.secure.app"
echo "  2. Zafiyetli uygulamayi calistir:   python -m app.vulnerable.app   (sadece localhost)"
echo "  3. Lokal Semgrep taramasi:          bash scripts/run_local_scan.sh"
echo "  4. Testler:                         pytest"
echo "  5. Tam demo:                        bash scripts/demo.sh"

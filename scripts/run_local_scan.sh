#!/usr/bin/env bash
# Semgrep ile lokal tarama yapar; CI ile ayni kurallar ve ayni degerlendirme.
# Cikis kodu: guvenlik kapisi basarisizsa 1.
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1

CONFIG_ARGS=(--config semgrep/custom/)
for ruleset in p/python p/flask p/secrets p/owasp-top-ten; do
  CONFIG_ARGS+=(--config "$ruleset")
done

echo "Semgrep Taramasi Basliyor..."
echo "================================"

echo ""
echo "--- 1) Ozel kural birim testleri (semgrep --test) ---"
semgrep --test --metrics=off --config semgrep/custom/ semgrep/tests/
TEST_RC=$?

echo ""
echo "--- 2) Zafiyetli kod (bulgu BEKLENIYOR) ---"
semgrep "${CONFIG_ARGS[@]}" --metrics=off --json --output vulnerable-report.json app/vulnerable/ 2>/dev/null
python scripts/semgrep_gate.py verify --report vulnerable-report.json \
  --expected semgrep/expected-vulnerable-findings.json
VERIFY_RC=$?

echo ""
echo "--- 3) Uretim kodu (guvenlik kapisi) ---"
semgrep "${CONFIG_ARGS[@]}" --metrics=off --json --output semgrep-report.json \
  app/secure/ notifications/ scripts/ 2>/dev/null
python scripts/semgrep_gate.py gate --report semgrep-report.json
GATE_RC=$?

if [ "$TEST_RC" -ne 0 ] || [ "$VERIFY_RC" -ne 0 ] || [ "$GATE_RC" -ne 0 ]; then
  echo ""
  echo "SONUC: BASARISIZ (kural testi=$TEST_RC, dogrulama=$VERIFY_RC, kapi=$GATE_RC)"
  exit 1
fi
echo ""
echo "SONUC: BASARILI"

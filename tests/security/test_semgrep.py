"""
Semgrep'in zafiyetli kodu yakalayip guvenli kodu gecirdigini dogrula.
CI ile ayni kural setleri ve ayni degerlendirme script'i (scripts/semgrep_gate.py)
kullanilir. Semgrep kurulu degilse bu testler atlanir (skip).
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts.semgrep_gate import evaluate_gate, evaluate_verify

ROOT = Path(__file__).resolve().parents[2]
# .github/workflows/security-pipeline.yml ile ayni olmali
REGISTRY_RULESETS = ["p/python", "p/flask", "p/secrets", "p/owasp-top-ten"]

pytestmark = [
    pytest.mark.semgrep,
    pytest.mark.skipif(shutil.which("semgrep") is None, reason="semgrep kurulu degil"),
]


def run_semgrep(*targets, registry=True):
    configs = ["--config", "semgrep/custom/"]
    if registry:
        for ruleset in REGISTRY_RULESETS:
            configs += ["--config", ruleset]
    result = subprocess.run(
        ["semgrep", *configs, "--json", "--metrics=off", *targets],
        capture_output=True, text=True, encoding="utf-8", timeout=300, cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def vulnerable_report():
    return run_semgrep("app/vulnerable/")


@pytest.fixture(scope="module")
def production_report():
    return run_semgrep("app/secure/", "notifications/")


def test_custom_rule_unit_tests_pass():
    """semgrep --test: her kural icin ruleid/ok satirlari dogru siniflanmali"""
    result = subprocess.run(
        ["semgrep", "--test", "--metrics=off", "--config", "semgrep/custom/", "semgrep/tests/"],
        capture_output=True, text=True, encoding="utf-8", timeout=300, cwd=ROOT,
    )
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-2000:]


def test_semgrep_passes_production_code(production_report):
    """Uretim kodunda tarama hatasiz ve SIFIR ERROR bulgusu olmali"""
    ok, lines = evaluate_gate(production_report)
    assert ok, "\n".join(lines)


def test_semgrep_catches_every_expected_vulnerability(vulnerable_report):
    """Zafiyetli koddaki her zafiyet, beklenen kuralla yakalanmali"""
    expected = json.loads((ROOT / "semgrep" / "expected-vulnerable-findings.json").read_text("utf-8"))
    ok, lines = evaluate_verify(vulnerable_report, expected)
    assert ok, "\n".join(lines)


def test_vulnerable_code_fails_the_gate(vulnerable_report):
    """Guvenlik kapisi zafiyetli kodu GECIRMEMELI"""
    ok, _ = evaluate_gate(vulnerable_report)
    assert not ok

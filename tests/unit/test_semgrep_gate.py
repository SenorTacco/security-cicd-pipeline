"""scripts/semgrep_gate.py degerlendirme mantigini test et (semgrep gerektirmez)."""
import json

import pytest

from scripts.semgrep_gate import evaluate_gate, evaluate_verify, main, normalize_path


def finding(rule, severity="ERROR", path="app/secure/app.py", line=1):
    return {
        "check_id": f"semgrep.custom.{rule}",
        "path": path,
        "start": {"line": line},
        "extra": {"severity": severity, "message": "Test bulgusu\nikinci satir"},
    }


def write(tmp_path, data, name="report.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


# ---------- gate ----------

def test_gate_passes_clean_report():
    ok, lines = evaluate_gate({"results": [], "errors": []})
    assert ok
    assert lines[-1].startswith("BASARILI")


def test_gate_passes_with_only_warnings():
    ok, _ = evaluate_gate({"results": [finding("x", "WARNING")], "errors": []})
    assert ok


def test_gate_fails_on_error_finding():
    ok, lines = evaluate_gate({"results": [finding("custom-sql-injection")], "errors": []})
    assert not ok
    assert any("custom-sql-injection" in line for line in lines)


def test_gate_fails_closed_on_scan_errors():
    """Kural/hedef hatasi varsa bulgu olmasa bile kapi gecmemeli"""
    report = {"results": [], "errors": [{"type": "Rule parse error", "message": "bozuk", "level": "error"}]}
    ok, lines = evaluate_gate(report)
    assert not ok
    assert any("fail-closed" in line for line in lines)


def test_gate_ignores_warn_level_scan_errors():
    report = {"results": [], "errors": [{"type": "Partial parsing", "level": "warn"}]}
    assert evaluate_gate(report)[0]


# ---------- verify ----------

EXPECTED = {
    "_aciklama": "yok sayilir",
    "app/vulnerable/database.py": ["custom-sql-injection"],
    "app/vulnerable/app.py": ["custom-os-popen-injection"],
}


def test_verify_passes_when_all_expected_found():
    report = {"results": [
        finding("custom-sql-injection", path="app/vulnerable/database.py"),
        finding("custom-os-popen-injection", path="app/vulnerable/app.py"),
    ]}
    ok, lines = evaluate_verify(report, EXPECTED)
    assert ok, lines


def test_verify_fails_when_one_rule_missing():
    """Toplam bulgu sayisi yuksek olsa bile tek bir kural eksikse basarisiz"""
    report = {"results": [finding("custom-os-popen-injection", path="app/vulnerable/app.py")] * 20}
    ok, lines = evaluate_verify(report, EXPECTED)
    assert not ok
    assert "  [YOK] app/vulnerable/database.py: custom-sql-injection" in lines


def test_verify_requires_rule_in_the_right_file():
    report = {"results": [
        finding("custom-sql-injection", path="app/vulnerable/app.py"),
        finding("custom-os-popen-injection", path="app/vulnerable/app.py"),
    ]}
    assert not evaluate_verify(report, EXPECTED)[0]


def test_verify_handles_windows_and_absolute_paths():
    report = {"results": [
        finding("custom-sql-injection", path="app\\vulnerable\\database.py"),
        finding("custom-os-popen-injection", path="/src/app/vulnerable/app.py"),
    ]}
    assert evaluate_verify(report, EXPECTED)[0]


def test_verify_fails_on_scan_errors():
    report = {"results": [
        finding("custom-sql-injection", path="app/vulnerable/database.py"),
        finding("custom-os-popen-injection", path="app/vulnerable/app.py"),
    ], "errors": [{"type": "Timeout", "level": "error"}]}
    assert not evaluate_verify(report, EXPECTED)[0]


@pytest.mark.parametrize("raw,expected", [
    ("./app/x.py", "app/x.py"),
    ("app\\x.py", "app/x.py"),
    ("app/x.py", "app/x.py"),
])
def test_normalize_path(raw, expected):
    assert normalize_path(raw) == expected


# ---------- CLI ----------

def test_cli_missing_report_fails_closed(tmp_path, capsys):
    assert main(["gate", "--report", str(tmp_path / "yok.json")]) == 1
    assert "bulunamadi" in capsys.readouterr().out


def test_cli_invalid_json_fails_closed(tmp_path):
    path = tmp_path / "bozuk.json"
    path.write_text("{bozuk", encoding="utf-8")
    assert main(["gate", "--report", str(path)]) == 1


def test_cli_unexpected_format_fails_closed(tmp_path):
    assert main(["gate", "--report", write(tmp_path, {"sonuc": []})]) == 1


def test_cli_gate_exit_codes(tmp_path):
    assert main(["gate", "--report", write(tmp_path, {"results": []})]) == 0
    assert main(["gate", "--report", write(tmp_path, {"results": [finding("x")]})]) == 1


def test_cli_verify(tmp_path):
    expected = write(tmp_path, EXPECTED, "expected.json")
    report = write(tmp_path, {"results": [
        finding("custom-sql-injection", path="app/vulnerable/database.py"),
        finding("custom-os-popen-injection", path="app/vulnerable/app.py"),
    ]})
    assert main(["verify", "--report", report, "--expected", expected]) == 0
    assert main(["verify", "--report", write(tmp_path, {"results": []}), "--expected", expected]) == 1


def test_cli_verify_requires_expected(tmp_path):
    with pytest.raises(SystemExit):
        main(["verify", "--report", write(tmp_path, {"results": []})])

"""
Webhook bildirim fonksiyonlarini test et.
Gercek webhook gondermez; payload olusturma, gonderim ve CLI akisini test eder.
"""
import json
import logging

import pytest

from notifications import send_alert
from notifications.send_alert import (
    build_discord_payload,
    build_slack_payload,
    parse_semgrep_report,
)

DISCORD_URL = "https://discord.com/api/webhooks/123456789/gizli-token-degeri"


def make_findings(count):
    return [
        {"rule_id": f"r{i}", "severity": "ERROR" if i % 2 else "WARNING",
         "file": "test.py", "line": i, "message": f"Bulgu {i}\ndetay"}
        for i in range(count)
    ]


# ---------- Rapor ayristirma ----------

def test_parse_semgrep_report(tmp_path):
    """Semgrep raporu dogru parse edilmeli"""
    fake_report = {
        "results": [
            {"check_id": "test-rule-1", "path": "test.py", "start": {"line": 10},
             "extra": {"severity": "ERROR", "message": "Test bulgusu"}},
            {"check_id": "test-rule-2", "path": "test2.py", "start": {"line": 20},
             "extra": {"severity": "WARNING", "message": "Test uyarisi"}},
        ]
    }
    report_path = tmp_path / "test-report.json"
    report_path.write_text(json.dumps(fake_report))

    summary = parse_semgrep_report(str(report_path))
    assert summary["total_findings"] == 2
    assert summary["errors"] == 1
    assert summary["warnings"] == 1
    assert len(summary["findings"]) == 2


def test_parse_missing_report():
    """Var olmayan rapor dosyasi bos sonuc donmeli"""
    assert parse_semgrep_report("/nonexistent/report.json")["total_findings"] == 0


def test_parse_invalid_json_report(tmp_path):
    path = tmp_path / "bozuk.json"
    path.write_text("{bozuk")
    assert parse_semgrep_report(str(path))["total_findings"] == 0


# ---------- Payload ----------

def test_discord_payload_structure():
    """Discord payload dogru formatta olmali"""
    summary = {"total_findings": 3, "errors": 2, "warnings": 1, "findings": make_findings(1)}
    embed = build_discord_payload(summary, alert_type="failure")["embeds"][0]
    assert "title" in embed
    assert "fields" in embed
    assert embed["color"] == 16711680  # Kirmizi


def test_discord_success_payload():
    """Discord basari bildirimi dogru formatta olmali"""
    payload = build_discord_payload({}, alert_type="success")
    assert payload["embeds"][0]["color"] == 65280  # Yesil


def test_slack_payload_structure():
    """Slack payload dogru formatta olmali"""
    summary = {"total_findings": 2, "errors": 1, "warnings": 1, "findings": make_findings(1)}
    payload = build_slack_payload(summary, alert_type="failure")
    assert len(payload["blocks"]) == 3


def test_slack_success_payload():
    assert "blocks" in build_slack_payload({}, alert_type="success")


@pytest.mark.parametrize("builder", [build_discord_payload, build_slack_payload])
def test_failure_payload_truncates_to_ten_findings(builder):
    summary = {"total_findings": 12, "errors": 6, "warnings": 6, "findings": make_findings(12)}
    text = json.dumps(builder(summary, alert_type="failure"), ensure_ascii=False)
    assert "...ve 2 bulgu daha" in text
    assert "Bulgu 9" in text and "Bulgu 10" not in text
    assert "detay" not in text  # sadece mesajin ilk satiri


@pytest.mark.parametrize("builder", [build_discord_payload, build_slack_payload])
def test_failure_payload_without_report_uses_message(builder):
    """Rapor olmayan job hatalarinda (testler, pip-audit) ozel mesaj gonderilir"""
    text = json.dumps(builder({}, alert_type="failure", message="Basarisiz: tests"))
    assert "Basarisiz: tests" in text


# ---------- Gonderim ----------

def test_send_webhook_retries_once(monkeypatch):
    attempts = []

    def flaky(url, payload):
        attempts.append(url)
        if len(attempts) == 1:
            raise ConnectionError("gecici hata")
        return True

    monkeypatch.setattr(send_alert, "_try_send", flaky)
    assert send_alert.send_webhook(DISCORD_URL, {"x": 1}) is True
    assert len(attempts) == 2


def test_send_webhook_gives_up_after_two_attempts(monkeypatch):
    monkeypatch.setattr(send_alert, "_try_send", lambda url, payload: False)
    assert send_alert.send_webhook(DISCORD_URL, {"x": 1}) is False


def test_send_webhook_does_not_log_url_secret(monkeypatch, caplog):
    """Webhook URL'inin token iceren kismi loglara yazilmamali"""
    monkeypatch.setattr(send_alert, "_try_send", lambda url, payload: True)
    with caplog.at_level(logging.INFO):
        send_alert.send_webhook(DISCORD_URL, {"x": 1})
    assert "discord.com" in caplog.text
    assert "gizli-token" not in caplog.text
    assert "123456789" not in caplog.text


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code
        self.text = "yanit"


@pytest.mark.parametrize("status,expected", [(204, True), (200, True), (400, False), (500, False)])
def test_try_send_status_codes(monkeypatch, status, expected):
    calls = []

    def fake_post(url, json, headers, timeout):
        calls.append((url, json, timeout))
        return FakeResponse(status)

    monkeypatch.setattr(send_alert, "USE_REQUESTS", True)
    monkeypatch.setattr(send_alert.requests, "post", fake_post)
    assert send_alert._try_send(DISCORD_URL, {"a": 1}) is expected
    assert calls == [(DISCORD_URL, {"a": 1}, 10)]


# ---------- CLI ----------

@pytest.fixture
def captured_sends(monkeypatch):
    sent = []
    monkeypatch.setattr(send_alert, "send_webhook", lambda url, payload: sent.append((url, payload)) or True)
    return sent


def run_cli(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["send_alert.py", *args])
    send_alert.main()


@pytest.mark.parametrize("url", ["", "$DISCORD_WEBHOOK_URL", "http://insecure.example.com/hook"])
def test_cli_skips_unconfigured_or_insecure_url(monkeypatch, captured_sends, url):
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, "--webhook-url", url, "--type", "success")
    assert exc.value.code == 0
    assert captured_sends == []


def test_cli_failure_with_report(monkeypatch, captured_sends, tmp_path):
    report = tmp_path / "r.json"
    report.write_text(json.dumps({"results": [
        {"check_id": "x", "path": "a.py", "start": {"line": 3},
         "extra": {"severity": "ERROR", "message": "SQLi"}}]}))
    run_cli(monkeypatch, "--webhook-url", DISCORD_URL, "--report", str(report))
    (url, payload), = captured_sends
    assert url == DISCORD_URL
    assert "SQLi" in payload["embeds"][0]["description"]


def test_cli_failure_with_message_only_slack(monkeypatch, captured_sends):
    run_cli(monkeypatch, "--webhook-url", "https://hooks.slack.com/services/T/B/X",
            "--platform", "slack", "--message", "Basarisiz job'lar: tests")
    (_, payload), = captured_sends
    assert "Basarisiz job'lar: tests" in json.dumps(payload)


def test_cli_success(monkeypatch, captured_sends, capsys):
    run_cli(monkeypatch, "--webhook-url", DISCORD_URL, "--type", "success", "--message", "Deploy OK")
    assert captured_sends[0][1]["embeds"][0]["description"] == "Deploy OK"
    assert "basariyla gonderildi" in capsys.readouterr().out


def test_cli_failure_without_report_or_message_sends_nothing(monkeypatch, captured_sends, capsys):
    run_cli(monkeypatch, "--webhook-url", DISCORD_URL)
    assert captured_sends == []
    assert "bulunamadi" in capsys.readouterr().out


def test_cli_reports_send_failure(monkeypatch, capsys):
    monkeypatch.setattr(send_alert, "send_webhook", lambda url, payload: False)
    run_cli(monkeypatch, "--webhook-url", DISCORD_URL, "--type", "success")
    assert "gonderilemedi" in capsys.readouterr().out

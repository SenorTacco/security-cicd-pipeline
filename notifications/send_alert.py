"""
Guvenlik Uyari Bildirim Sistemi
================================
CI/CD pipeline'indan cagrilarak Semgrep bulgularini
Discord veya Slack webhook'una gonderir.

Kullanim:
  python send_alert.py --report semgrep-report.json --webhook-url <URL>
  python send_alert.py --type success --message "Deploy OK" --webhook-url <URL>
  python send_alert.py --type failure --message "Testler basarisiz" --webhook-url <URL>
"""

import json
import sys
import argparse
import logging
from datetime import datetime, timezone
from urllib.parse import urlsplit

# Loglama yapilandirmasi
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# requests kutuphanesi yoksa urllib kullan
try:
    import requests
    USE_REQUESTS = True
except ImportError:
    import urllib.request
    import urllib.error
    USE_REQUESTS = False


def parse_semgrep_report(report_path):
    """
    Semgrep JSON raporunu oku ve ozetini cikar.
    """
    try:
        with open(report_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        logger.error("Rapor dosyasi bulunamadi: %s", report_path)
        return {"total_findings": 0, "errors": 0, "warnings": 0, "findings": []}
    except json.JSONDecodeError:
        logger.error("Rapor dosyasi gecerli JSON degil: %s", report_path)
        return {"total_findings": 0, "errors": 0, "warnings": 0, "findings": []}

    results = data.get("results", [])
    findings = []

    for result in results:
        severity = result.get("extra", {}).get("severity", "WARNING")
        finding = {
            "rule_id": result.get("check_id", "unknown"),
            "severity": severity,
            "file": result.get("path", "unknown"),
            "line": result.get("start", {}).get("line", 0),
            "message": result.get("extra", {}).get("message", "Aciklama yok")
        }
        findings.append(finding)

    errors = [f for f in findings if f["severity"] == "ERROR"]
    warnings = [f for f in findings if f["severity"] == "WARNING"]

    summary = {
        "total_findings": len(findings),
        "errors": len(errors),
        "warnings": len(warnings),
        "findings": findings
    }

    logger.info(
        "Rapor ozeti: %d toplam, %d hata, %d uyari",
        summary["total_findings"], summary["errors"], summary["warnings"]
    )
    return summary


def _finding_lines(findings, bold):
    """Bulgu listesini (en fazla 10) okunabilir satirlara cevir."""
    lines = []
    for finding in findings[:10]:
        severity_icon = "HATA" if finding["severity"] == "ERROR" else "UYARI"
        short_msg = finding["message"].strip().split("\n")[0][:100]
        lines.append(f"{bold}{finding['file']}:{finding['line']}{bold} — [{severity_icon}] {short_msg}")
    if len(findings) > 10:
        lines.append(f"...ve {len(findings) - 10} bulgu daha")
    return lines


def _failure_text(report_summary, message, bold):
    """Hata bildiriminin aciklama metni: ozel mesaj + (varsa) bulgu detaylari."""
    lines = [message] if message else []
    lines.extend(_finding_lines(report_summary.get("findings", []), bold))
    return "\n".join(lines) if lines else "Detay bulunamadi."


def build_discord_payload(report_summary, alert_type="failure", message=""):
    """
    Discord Embed formatinda mesaj olustur.
    """
    now = datetime.now(timezone.utc).isoformat()

    if alert_type == "success":
        return {
            "embeds": [{
                "title": "Deploy Basarili",
                "color": 65280,  # Yesil
                "description": message or "Tum guvenlik kontrolleri gecti ve deploy basariyla tamamlandi.",
                "footer": {"text": "CI/CD Guvenlik Boru Hatti"},
                "timestamp": now
            }]
        }

    # Basarisizlik (guvenlik uyarisi) bildirimi
    description = _failure_text(report_summary, message, bold="**")

    return {
        "embeds": [{
            "title": "GUVENLIK UYARISI — Pipeline Durduruldu",
            "color": 16711680,  # Kirmizi
            "fields": [
                {"name": "Toplam Bulgu", "value": str(report_summary.get("total_findings", 0)), "inline": True},
                {"name": "Kritik (ERROR)", "value": str(report_summary.get("errors", 0)), "inline": True},
                {"name": "Uyari (WARNING)", "value": str(report_summary.get("warnings", 0)), "inline": True}
            ],
            "description": description,
            "footer": {"text": "CI/CD Guvenlik Boru Hatti"},
            "timestamp": now
        }]
    }


def build_slack_payload(report_summary, alert_type="failure", message=""):
    """
    Slack Block Kit formatinda mesaj olustur.
    """
    if alert_type == "success":
        return {
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": "Deploy Basarili"}
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": message or "Tum guvenlik kontrolleri gecti ve deploy basariyla tamamlandi."
                    }
                }
            ]
        }

    # Basarisizlik bildirimi
    details_text = _failure_text(report_summary, message, bold="*")

    return {
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "GUVENLIK UYARISI — Pipeline Durduruldu"}
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Toplam Bulgu:* {report_summary.get('total_findings', 0)}"},
                    {"type": "mrkdwn", "text": f"*Kritik:* {report_summary.get('errors', 0)}"},
                    {"type": "mrkdwn", "text": f"*Uyari:* {report_summary.get('warnings', 0)}"}
                ]
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": details_text}
            }
        ]
    }


def _try_send(webhook_url, payload):
    """Tek bir webhook gonderme denemesi yapar. Basarida True doner."""
    json_payload = json.dumps(payload)
    if USE_REQUESTS:
        response = requests.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        if 200 <= response.status_code < 300:
            return True
        logger.error("Webhook hatasi: HTTP %d — %s", response.status_code, response.text)
        return False
    else:
        req = urllib.request.Request(
            webhook_url,
            data=json_payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            status = response.getcode()
            if 200 <= status < 300:
                return True
            logger.error("Webhook hatasi: HTTP %d", status)
            return False


def send_webhook(webhook_url, payload):
    """
    Webhook URL'ine POST istegi gonder.
    Basarisiz olursa bir kez daha dener.
    """
    # Webhook URL'i bir secret'tir; GitHub sadece tam degeri maskeler, bu
    # yuzden URL'in herhangi bir parcasi yerine sadece host loglanir.
    logger.info("Webhook'a bildirim gonderiliyor: %s", urlsplit(webhook_url).netloc or "?")

    for attempt in range(1, 3):
        try:
            if _try_send(webhook_url, payload):
                logger.info("Bildirim basariyla gonderildi (deneme %d)", attempt)
                return True
        except Exception as e:
            logger.error("Deneme %d basarisiz: %s", attempt, str(e))
        if attempt < 2:
            logger.info("Tekrar deneniyor...")

    return False


def main():
    """
    Komut satiri arguemanlari ile bildirim gonder.
    """
    parser = argparse.ArgumentParser(description="CI/CD Guvenlik Bildirimi")
    parser.add_argument("--report", help="Semgrep rapor dosyasi yolu")
    parser.add_argument("--webhook-url", required=True,
                        help="Webhook URL (bos ise bildirim atlanir)")
    parser.add_argument("--type", default="failure", choices=["failure", "success"])
    parser.add_argument("--message", default="", help="Ozel mesaj")
    parser.add_argument("--platform", default="discord", choices=["discord", "slack"])

    args = parser.parse_args()

    # Webhook URL bossa veya placeholder ise sessizce cik
    if not args.webhook_url or args.webhook_url.startswith("$"):
        print("Webhook URL yapilandirilmamis, bildirim atlaniyor.")
        sys.exit(0)

    if urlsplit(args.webhook_url).scheme != "https":
        print("Webhook URL https ile baslamali, bildirim atlaniyor.")
        sys.exit(0)

    builder = build_slack_payload if args.platform == "slack" else build_discord_payload
    payload = None

    if args.type == "failure" and (args.report or args.message):
        summary = parse_semgrep_report(args.report) if args.report else {}
        payload = builder(summary, alert_type="failure", message=args.message)
    elif args.type == "success":
        payload = builder({}, alert_type="success", message=args.message)

    if payload:
        success = send_webhook(args.webhook_url, payload)
        if success:
            print("Bildirim basariyla gonderildi.")
        else:
            print("Bildirim gonderilemedi, ancak pipeline devam ediyor.")
    else:
        print("Olusturulacak bildirim bulunamadi.")


if __name__ == "__main__":
    main()

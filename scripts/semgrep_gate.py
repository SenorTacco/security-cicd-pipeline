"""
semgrep_gate.py - Semgrep JSON raporunu degerlendiren guvenlik kapisi
=====================================================================
CI'da iki modda kullanilir:

  gate   : Uretim kodu raporu. Taramada hata (errors) varsa veya ERROR
           seviyesinde bulgu varsa cikis kodu 1 (pipeline durur).
           Rapor yoksa / bozuksa da 1 doner (fail-closed).

  verify : Zafiyetli demo kodu raporu. Beklenen her (dosya, kural) cifti
           raporda bulunmali; eksik varsa kural seti bozulmus demektir.

Kullanim:
  python scripts/semgrep_gate.py gate   --report semgrep-report.json
  python scripts/semgrep_gate.py verify --report vulnerable-report.json \\
      --expected semgrep/expected-vulnerable-findings.json
"""
import argparse
import json
import sys
from collections import defaultdict


class ReportError(Exception):
    """Rapor okunamadi veya beklenen formatta degil."""


def load_report(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise ReportError(f"Rapor dosyasi bulunamadi: {path}") from None
    except json.JSONDecodeError as exc:
        raise ReportError(f"Rapor gecerli JSON degil: {path} ({exc})") from None
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise ReportError(f"Rapor beklenen Semgrep formatinda degil: {path}")
    return data


def normalize_path(path):
    """Windows ve Linux raporlarini ayni sekilde karsilastirmak icin."""
    path = path.replace("\\", "/")
    while path.startswith("./"):
        path = path[2:]
    return path


def short_rule_id(check_id):
    """'semgrep.custom.custom-sql-injection' -> 'custom-sql-injection'"""
    return check_id.rsplit(".", 1)[-1]


def severity_of(result):
    return result.get("extra", {}).get("severity", "?")


def describe(result):
    msg = result.get("extra", {}).get("message", "?").strip().splitlines() or ["?"]
    return (f"[{severity_of(result)}] {normalize_path(result.get('path', '?'))}:"
            f"{result.get('start', {}).get('line', '?')} "
            f"{short_rule_id(result.get('check_id', '?'))} - {msg[0][:100]}")


def scan_errors(report):
    """Taramayi eksik birakan hatalar (kural ayrisma, hedef okunamama vb.)."""
    return [e for e in report.get("errors", []) if e.get("level", "error") != "warn"]


def evaluate_gate(report):
    """(basarili_mi, mesaj_satirlari) dondurur."""
    lines = []
    results = report["results"]
    errors = [r for r in results if severity_of(r) == "ERROR"]
    warnings = [r for r in results if severity_of(r) == "WARNING"]
    lines.append(f"Toplam bulgu: {len(results)} ({len(errors)} ERROR, {len(warnings)} WARNING)")
    lines.extend("  " + describe(r) for r in results)

    problems = scan_errors(report)
    if problems:
        lines.append(f"HATA: Semgrep taramasi {len(problems)} hata ile tamamlandi; "
                     "taranmayan kod olabilir (fail-closed):")
        lines.extend(f"  - {p.get('type', '?')}: {str(p.get('message', ''))[:200]}"
                     for p in problems)
        return False, lines
    if errors:
        lines.append(f"HATA: {len(errors)} adet ERROR seviyesinde guvenlik acigi bulundu!")
        return False, lines
    lines.append("BASARILI: Kritik guvenlik acigi bulunamadi.")
    return True, lines


def evaluate_verify(report, expected):
    """Beklenen her kuralin ilgili dosyada tetiklendigini dogrular."""
    lines = []
    found = defaultdict(set)
    for r in report["results"]:
        found[normalize_path(r.get("path", ""))].add(short_rule_id(r.get("check_id", "")))

    missing = []
    for path, rules in expected.items():
        if path.startswith("_"):
            continue  # aciklama alanlari
        path = normalize_path(path)
        # Rapor, taramanin calistigi dizine gore goreli veya mutlak yol icerebilir
        matched = set().union(*(v for k, v in found.items() if k == path or k.endswith("/" + path)))
        for rule in rules:
            status = "OK " if rule in matched else "YOK"
            lines.append(f"  [{status}] {path}: {rule}")
            if rule not in matched:
                missing.append((path, rule))

    problems = scan_errors(report)
    if problems:
        lines.append(f"HATA: Semgrep taramasi {len(problems)} hata ile tamamlandi.")
        return False, lines
    if missing:
        lines.append(f"HATA: {len(missing)} beklenen bulgu tespit edilemedi! "
                     "Kural seti bozulmus olabilir.")
        return False, lines
    lines.append(f"BASARILI: Beklenen tum bulgular tespit edildi "
                 f"(toplam {len(report['results'])} bulgu).")
    return True, lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="Semgrep guvenlik kapisi")
    parser.add_argument("mode", choices=["gate", "verify"])
    parser.add_argument("--report", required=True, help="Semgrep JSON rapor yolu")
    parser.add_argument("--expected", help="verify modu icin beklenen bulgular (JSON)")
    args = parser.parse_args(argv)

    try:
        report = load_report(args.report)
        if args.mode == "gate":
            ok, lines = evaluate_gate(report)
        else:
            if not args.expected:
                parser.error("verify modu --expected gerektirir")
            with open(args.expected, encoding="utf-8") as fh:
                expected = json.load(fh)
            ok, lines = evaluate_verify(report, expected)
    except (ReportError, OSError, json.JSONDecodeError) as exc:
        print(f"HATA: {exc}")
        return 1

    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

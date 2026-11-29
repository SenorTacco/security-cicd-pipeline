# Sistem Mimarisi

## Genel Bakis

Bu proje, yazilimcilarin canli sisteme zafiyetli kod gondermesini engelleyen otomatik
guvenlik kapilari (security gates) insa eder. GitHub Actions, Semgrep, gitleaks,
pip-audit, Trivy ve webhook bildirimleri kullanarak tam otomatik bir DevSecOps
boru hatti saglar.

Hedef kullanici: DevSecOps ekipleri, yazilim muhendisleri, guvenlik analistleri.

## Mimari Diyagram

```
Developer --> Git Push / PR --> GitHub Actions
                                     |
     +-------------+-------------+---+---------+-------------+
     |             |             |             |             |
 Guvenlik      Kural         Secret        Testler      Bagimlilik
 Kapisi        Dogrulama     Taramasi      (pytest +    Denetimi
 (Semgrep,     (semgrep      (gitleaks,    coverage)    (pip-audit)
  uretim        --test +      tum gecmis)
  kodu)         beklenen
                bulgular)
     |             |             |             |             |
     +-------------+------+------+-------------+-------------+
                          |
               HEPSI PASS | HERHANGI BIRI FAIL --> Hata Bildirimi
                          |                        (Discord/Slack)
                  Docker Build
           hadolint -> build -> Trivy -> smoke test
                          |
                Deploy (sadece main,
               "production" environment)
```

Not: Guvenlik kapisi sadece uretim kodunu (`app/secure/`, `notifications/`,
`scripts/`) tarar. Zafiyetli demo kod (`app/vulnerable/`) ayri bir job'da
taranir ve orada **beklenen her kuralin tetiklenmesi** gerekir — bu, kural
setinin calistigini her push'ta kanitlar.

## Bilesen Aciklamalari

| Bilesen | Klasor | Aciklama |
|---------|--------|----------|
| Zafiyetli API | `app/vulnerable/` | Demo amacli kasitli zafiyetli Flask API |
| Guvenli API | `app/secure/` | Tum zafiyetleri giderilmis uretim versiyonu (`create_app()` fabrikasi) |
| Semgrep Kurallari | `semgrep/custom/` | Ozel guvenlik tarama kurallari |
| Kural Testleri | `semgrep/tests/` | `semgrep --test` birim testleri |
| Guvenlik Kapisi | `scripts/semgrep_gate.py` | Semgrep raporunu degerlendiren (fail-closed) script |
| CI/CD Pipeline | `.github/workflows/` | GitHub Actions guvenlik kapisi |
| Docker | `docker/` | Multi-stage, non-root, gunicorn ile konteynerizasyon |
| Bildirimler | `notifications/` | Discord/Slack webhook entegrasyonu |
| Testler | `tests/` | Birim, guvenlik ve entegrasyon testleri |
| Scriptler | `scripts/` | Kurulum, tarama, smoke test ve demo script'leri |

## Veri Akisi

1. Gelistirici kod yazar ve GitHub'a push eder / PR acar
2. GitHub Actions otomatik tetiklenir; bes kontrol paralel calisir:
   - **Guvenlik Kapisi:** Semgrep uretim kodunu tarar; ERROR bulgusu veya
     tarama hatasi varsa pipeline durur
   - **Kural Dogrulama:** Kural birim testleri + zafiyetli kodda kural bazinda
     beklenen bulgular; biri bile eksikse pipeline durur
   - **Secret Taramasi:** gitleaks tum git gecmisini tarar
   - **Testler:** pytest; coverage %90'in altindaysa basarisiz
   - **Bagimlilik Denetimi:** pip-audit bilinen CVE'leri kontrol eder
3. Tum kontroller gecerse: Dockerfile lint'lenir, imaj olusturulur, Trivy ile
   taranir (duzeltmesi olan HIGH/CRITICAL acik -> dur) ve konteyner smoke
   testinden gecer
4. Bunlar basariliysa: deploy adimina gecilir (sadece main branch)
5. Herhangi bir adim basarisiz olursa Discord/Slack'e hangi job'larin
   basarisiz oldugu ve calisma linki gonderilir

## Guvenlik Katmanlari

- **Katman 1:** Semgrep statik analiz (SAST) + kural setinin kendini dogrulamasi
- **Katman 2:** gitleaks ile secret taramasi (tum gecmis)
- **Katman 3:** pip-audit (SCA) + Trivy imaj taramasi + Dependabot guncellemeleri
- **Katman 4:** GitHub Actions security gate (otomatik engel, minimal izinler,
  SHA ile sabitlenmis action'lar)
- **Katman 5:** Docker guvenlik uygulamalari (multi-stage, pip'siz imaj,
  sabit UID'li non-root kullanici, healthcheck, smoke test)
- **Katman 6:** Uygulama seviyesi: girdi dogrulama, SSRF engeli, guvenlik
  basliklari, JSON hata yanitlari, fail-closed yapilandirma
- **Katman 7:** Webhook bildirimleri (anlik farkindalik)

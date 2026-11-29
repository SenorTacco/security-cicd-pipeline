# Katkida Bulunma Rehberi

## Yeni Guvenlik Kurali Ekleme

1. `semgrep/custom/` altinda yeni bir `.yml` dosyasi olusturun
2. Semgrep kural formatini takip edin:
   ```yaml
   rules:
     - id: custom-kural-adi
       pattern: |
         <tespit edilecek kod deseni>
       message: >
         Aciklama ve duzeltme onerisi
       severity: ERROR veya WARNING
       languages: [python]
       metadata:
         category: security
         cwe: "CWE-XXX"
   ```
   Yanlis pozitif riski dusukse `ERROR` (build'i durdurur), sezgisel bir
   kuralsa `WARNING` kullanin.
3. Ayni isimle `semgrep/tests/<dosya-adi>.py` test dosyasi yazin; yakalanmasi
   gereken satirlarin ustune `# ruleid: custom-kural-adi`, yakalanmamasi
   gerekenlerin ustune `# ok: custom-kural-adi` ekleyin ve calistirin:
   ```bash
   semgrep --test --config semgrep/custom/ semgrep/tests/
   ```
4. Kural zafiyetli demo kodda (`app/vulnerable/`) bir ornegi yakaliyorsa
   `semgrep/expected-vulnerable-findings.json` dosyasina ekleyin
5. Guvenli kodun kurali tetiklemedigini dogrulayin:
   ```bash
   bash scripts/run_local_scan.sh
   ```
6. Test dosyalarina **sadece sahte** credential yazin

## Test Yazma

1. Uygun test klasorunu secin:
   - `tests/unit/` - Bagimsiz birim testleri
   - `tests/security/` - Guvenlik testleri (saldiri senaryolari, Semgrep)
   - `tests/integration/` - Entegrasyon testleri
2. Test dosyasi adi `test_` ile baslamali
3. conftest.py'deki fixture'lari kullanin: `secure_client`, `secure_app`,
   `vulnerable_client`, `fake_dns` (sahte DNS), `fake_ping` (sahte ping).
   Testler ag erisimine bagli olmamali.
4. Ortam degiskenlerini `os.environ` yerine `monkeypatch` ile degistirin
5. Testleri calistirin:
   ```bash
   pytest --cov
   ```

## PR Acma Sureci

1. Feature branch olusturun: `git checkout -b feature/aciklama`
2. Degisikliklerinizi yapin
3. Testlerin ve coverage esiginin gectiginden emin olun: `pytest --cov`
4. Semgrep taramasi yapin: `bash scripts/run_local_scan.sh`
5. PR acin ve asagidaki bilgileri ekleyin:
   - Ne degistirildi
   - Neden degistirildi
   - Nasil test edildi

## Kod Standartlari

- Python kodu PEP 8 uyumlu olmali
- Turkce yorum satirlari kullanin
- Tum hassas degerler ortam degiskenlerinden okunmali; zorunlu bir deger
  eksikse uygulama baslamamali (sessiz varsayilan deger yok)
- Yeni endpoint'ler tip + format + uzunluk dogrulamasi icermeli
  (`re.fullmatch` kullanin; `^...$` sondaki `\n`'i kabul eder)
- Kullanici girdisi loglanacaksa `%r` ile loglanmali (log injection)
- Guvenli kodda Semgrep sifir ERROR bulgusu raporlamali

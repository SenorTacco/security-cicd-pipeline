# Guvenlik Kurallari Referansi

Bu dokuman, projede kullanilan Semgrep kurallarini ve yakaladiklari
zafiyetleri aciklar.

Guvenlik kapisi **ERROR** seviyesindeki bulgularda pipeline'i durdurur;
WARNING bulgulari raporlanir ama build'i durdurmaz. Yanlis pozitif riski
dusuk olan kurallar ERROR, sezgisel (heuristic) kurallar WARNING seviyesindedir.

## Kurallar Nasil Test Edilir?

Her kural dosyasinin (`semgrep/custom/<ad>.yml`) ayni isimli bir test dosyasi
vardir (`semgrep/tests/<ad>.py`). Test dosyasinda:

- `# ruleid: <kural-id>` yorumundan sonraki satir **yakalanmalidir**
- `# ok: <kural-id>` yorumundan sonraki satir **yakalanmamalidir**

```bash
semgrep --test --config semgrep/custom/ semgrep/tests/
```

Ayrica `semgrep/expected-vulnerable-findings.json`, zafiyetli demo kodda
(`app/vulnerable/`) hangi dosyada hangi kuralin tetiklenmesi gerektigini
listeler. CI'daki **Kural Dogrulama** job'u ikisini de calistirir; tek bir
beklenti bile karsilanmazsa pipeline durur.

## Ozel Kurallar (semgrep/custom/)

### 1. SQL Injection - Taint Analizi (CWE-89)

- **Kural:** `custom-sql-injection` (`sql-injection.yml`)
- **Severity:** ERROR
- **Yakaladigi:** Disaridan gelen verinin (Flask `request` nesnesi **veya** bir
  fonksiyonun parametresi) `execute()` / `executemany()` / `executescript()`
  cagrisinin **sorgu metnine** akmasi. String birlestirme (`+`), `%`,
  `.format()` ve f-string'in hepsi yakalanir; degisken uzerinden gecse bile.
- **Yakalamadigi (bilincli):** Parametre olarak verilen degerler
  (`execute("... = ?", (x,))`) ve `int()`/`float()` ile sayiya cevrilen degerler.
- **Neden tehlikeli:** Saldirgan SQL komutlari enjekte ederek veritabanini manipule eder
- **Duzeltme:**
  ```python
  # Yanlis
  query = "SELECT * FROM users WHERE username = '" + username + "'"
  cursor.execute(query)

  # Dogru
  cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
  ```

### 2. Guvensiz Deserialization (CWE-502)

- **Kural:** `custom-insecure-deserialization` (`insecure-deserialization.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `pickle`, `_pickle`, `dill`, `marshal`, `shelve`,
  `jsonpickle.decode`, `yaml.unsafe_load`/`full_load` ve `SafeLoader`
  olmadan `yaml.load`
- **Neden tehlikeli:** Bu formatlar veriyi acarken rastgele kod calistirabilir
- **Duzeltme:** JSON veya `yaml.safe_load()` kullanin

### 3. Hard-coded AWS Key (CWE-798)

- **Kural:** `custom-hardcoded-aws-key` (`hardcoded-secrets.yml`)
- **Severity:** ERROR
- **Yakaladigi:** AWS_ACCESS_KEY_ID ve AWS_SECRET_ACCESS_KEY'in koda gomulmesi
- **Duzeltme:**
  ```python
  # Yanlis
  AWS_ACCESS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"

  # Dogru
  AWS_ACCESS_KEY_ID = os.environ.get("AWS_ACCESS_KEY_ID")
  ```

### 4. Bilinen Token Formatlari (CWE-798)

- **Kural:** `custom-hardcoded-known-token` (`hardcoded-secrets.yml`)
- **Severity:** ERROR
- **Yakaladigi:** Degisken adindan bagimsiz olarak bilinen saglayici on ekleri:
  AWS (`AKIA`/`ASIA`), GitHub (`ghp_`, `github_pat_`...), GitLab (`glpat-`),
  Slack (`xoxb-`...), OpenAI (`sk-`), Stripe (`sk_live_`), Google (`AIza`)
- **Duzeltme:** Token'i hemen iptal edin (rotate), ortam degiskeninden okuyun

### 5. URL'e Gomulu Credential (CWE-798)

- **Kural:** `custom-hardcoded-credential-url` (`hardcoded-secrets.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `postgresql://user:sifre@host/db` gibi kullanici:sifre iceren adresler

### 6. Arguman / Sozluk Olarak Sabit Credential (CWE-798)

- **Kural:** `custom-hardcoded-credential-argument` (`hardcoded-secrets.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `connect(password="...")`, `{"api_key": "..."}`,
  `requests.get(..., auth=("user", "pass"))`. Anahtar adi tam eslesme ile
  kontrol edilir (`token_type` gibi alanlar yakalanmaz); bos degerler yok sayilir.

### 7. Flask SECRET_KEY (CWE-798)

- **Kural:** `custom-flask-hardcoded-secret-key` (`hardcoded-secrets.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `app.secret_key = "..."`, `app.config["SECRET_KEY"] = "..."`,
  `app.config.update(SECRET_KEY="...")`
- **Neden tehlikeli:** Anahtari bilen herkes oturum cerezlerini sahteleyebilir

### 8. Hard-coded Password/Secret - Sezgisel (CWE-798)

- **Kural:** `custom-hardcoded-password` (`hardcoded-secrets.yml`)
- **Severity:** WARNING
- **Yakaladigi:** Degisken adinda password, secret, key, token gecen sabit
  string atamalari. Yanlis pozitif uretebildigi icin (or. `SORT_KEY = "name"`)
  build'i durdurmaz.

### 9. OS Command Injection - os.popen / getoutput (CWE-78)

- **Kural:** `custom-os-popen-injection` (`command-injection.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `os.popen()`, `subprocess.os.popen()`,
  `subprocess.getoutput()`, `subprocess.getstatusoutput()` (hepsi her zaman shell kullanir)
- **Duzeltme:**
  ```python
  # Yanlis
  result = subprocess.os.popen("ping -c 1 " + host).read()

  # Dogru
  result = subprocess.run(["ping", "-c", "1", host], capture_output=True, text=True)
  ```

### 10. OS Command Injection - os.system (CWE-78)

- **Kural:** `custom-os-system-injection` (`command-injection.yml`)
- **Severity:** ERROR

### 11. subprocess shell=True (CWE-78)

- **Kural:** `custom-subprocess-shell-true` (`command-injection.yml`)
- **Severity:** WARNING
- **Yakaladigi:** `run`/`call`/`Popen`/`check_output`/`check_call` + `shell=True`.
  Kullanici girdisinin aktigi durumlar `p/python` kurallariyla ayrica ERROR
  olarak yakalanir.

### 12. Ortam Degiskeni Sizintisi (CWE-215)

- **Kural:** `custom-env-vars-exposure` (`sensitive-data-exposure.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `dict(os.environ)` ile tum ortam degiskenlerinin disariya acilmasi

### 13. Flask Debug Mode (CWE-215)

- **Kural:** `custom-flask-debug-enabled` (`sensitive-data-exposure.yml`)
- **Severity:** ERROR
- **Yakaladigi:** `app.run(..., debug=True)`
- **Neden tehlikeli:** Werkzeug debugger'i, erisebilen herkese sunucuda kod
  calistirma imkani verir
- **Duzeltme:**
  ```python
  debug = os.environ.get("DEBUG_MODE", "false").lower() == "true"
  app.run(host=host, port=port, debug=debug)
  ```

## Hazir Kural Setleri

| Kural Seti | Komut | Aciklama |
|------------|-------|----------|
| Python Guvenlik | `p/python` | Python'a ozel genel guvenlik kurallari |
| Flask Guvenlik | `p/flask` | Flask framework zafiyetleri |
| Secret Tespiti | `p/secrets` | Hard-coded credential tespiti |
| OWASP Top 10 | `p/owasp-top-ten` | OWASP en yaygin 10 zafiyet |

## Secret Taramasi (gitleaks)

Semgrep sadece kodu tarar; gitleaks ise **tum git gecmisini** (silinmis
dosyalar ve eski commit'ler dahil) tarar. Yapilandirma `.gitleaks.toml`
dosyasindadir: varsayilan kurallar + bilincli sahte secret iceren iki yol
(`app/vulnerable/config.py`, `semgrep/tests/`) icin istisna.

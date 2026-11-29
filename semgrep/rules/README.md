# Semgrep Kural Setleri

## Kullanilan Hazir Kural Setleri

| Kural Seti         | Komut               | Aciklama                              |
|---------------------|---------------------|---------------------------------------|
| Python Guvenlik     | `p/python`          | Python'a ozel genel guvenlik kurallari|
| Flask Guvenlik      | `p/flask`           | Flask framework zafiyetleri           |
| Secret Tespiti      | `p/secrets`         | Hard-coded credential tespiti         |
| OWASP Top 10        | `p/owasp-top-ten`   | OWASP en yaygin 10 zafiyet           |

## Ozel Kurallar

`custom/` klasorunde projeye ozel yazilmis kurallar bulunur (her birinin
birim testi `tests/` altinda ayni isimle durur; `semgrep --test` ile kosulur):
- `hardcoded-secrets.yml` → AWS key, bilinen token formatlari, URL/arguman icinde credential, Flask SECRET_KEY, sezgisel password/token tespiti
- `sql-injection.yml` → Taint analizi ile SQL Injection (birlestirme, %, .format(), f-string)
- `command-injection.yml` → os.popen, subprocess.getoutput, os.system, subprocess shell=True tespiti
- `insecure-deserialization.yml` → pickle, marshal, dill, shelve, guvensiz yaml.load tespiti
- `sensitive-data-exposure.yml` → Ortam degiskeni sizintisi ve debug mode tespiti

Ayrintilar icin: [docs/SECURITY_RULES.md](../../docs/SECURITY_RULES.md)

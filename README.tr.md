# Kendi Kendini Denetleyen Guvenli CI/CD Boru Hatti

[![Security Pipeline](https://github.com/SenorTacco/security-cicd-pipeline/actions/workflows/security-pipeline.yml/badge.svg)](https://github.com/SenorTacco/security-cicd-pipeline/actions/workflows/security-pipeline.yml)

> English version: [README.md](README.md)

Yazilimcilarin canli sisteme zafiyetli kod gondermesini engelleyen otomatik
guvenlik kapilari (security gates) iceren CI/CD boru hatti.

## Ne Yapar?

Bir gelistirici kodu push ettiginde GitHub Actions uzerinde su kontroller calisir:

| Job | Gorev | Basarisiz Olursa |
|-----|-------|------------------|
| **Guvenlik Kapisi** | Uretim kodu (`app/secure/`, `notifications/`, `scripts/`) Semgrep ile taranir; ERROR bulgusu **veya tarama hatasi** varsa durur (fail-closed) | Deploy engellenir |
| **Kural Dogrulama** | `semgrep --test` ile her kuralin birim testleri kosulur; zafiyetli demo kodda (`app/vulnerable/`) **beklenen her kuralin** tetiklendigi dogrulanir | Kural seti bozulmus demektir, pipeline durur |
| **Secret Taramasi** | Tum git gecmisi gitleaks ile taranir | Pipeline durur |
| **Testler** | pytest ile guvenlik, entegrasyon ve birim testleri + coverage esigi (%90) | Pipeline durur |
| **Bagimlilik Denetimi** | pip-audit ile bilinen CVE'ler kontrol edilir | Pipeline durur |
| **Docker Build** | hadolint -> build -> Trivy imaj taramasi -> konteyner smoke testi | Deploy engellenir |
| **Deploy** | Sadece `main` branch'te, `production` environment'i ile | - |
| **Hata Bildirimi** | Yukaridaki job'lardan **herhangi biri** basarisiz olursa Discord/Slack'e uyari | - |

Boylece pipeline hem uretim kodunu korur hem de kendi guvenlik kurallarinin
calistigini her push'ta dogrular.

## Hizli Baslangic

```bash
# 1. Repo'yu klonla
git clone https://github.com/SenorTacco/security-cicd-pipeline.git
cd security-cicd-pipeline

# 2. Kurulumu calistir (bagimliliklar + rastgele API_SECRET_KEY ile .env)
bash scripts/setup.sh

# 3. Guvenli API'yi calistir (repo kokunden)
python -m app.secure.app

# 4. Demo'yu izle
bash scripts/demo.sh
```

`API_SECRET_KEY` **zorunludur**: tanimli degilse uygulama varsayilan bir
anahtarla calismak yerine baslatilirken hata verir.

Ayrintili kurulum (webhook, GitHub Secrets vb.) icin [Kurulum Rehberi](docs/SETUP_GUIDE.md).

## API

| Endpoint | Aciklama |
|----------|----------|
| `GET /` | Durum kontrolu |
| `GET /api/user?username=<ad>` | Kullanici arama. `username`: `[A-Za-z0-9_]{1,32}`. Yanit: `{"users": [{"id": 1, "username": "admin", "email": "admin@example.com"}]}` |
| `POST /api/ping` `{"host": "<ad/IP>"}` | Host'a tek ping. Ic ag / loopback / link-local (bulut metadata) hedefleri `403` ile reddedilir. Yanitlar: `200` basarili, `400` gecersiz girdi, `403` izin verilmeyen hedef, `502` host yanit vermedi, `504` zaman asimi |

Tum hata yanitlari JSON'dur (`{"error": "..."}`); her yanitta guvenlik
basliklari (CSP, X-Frame-Options, X-Content-Type-Options...) bulunur.

## Ozellikler

- **Statik Analiz:** Semgrep ile SQL Injection (taint analizi), Command
  Injection, guvensiz deserialization ve hard-coded secret tespiti
- **Kendini Dogrulama:** Her ozel kuralin `ruleid`/`ok` birim testleri ve
  zafiyetli demo kodda kural bazinda beklenen bulgu kontrolu
- **Secret Taramasi:** gitleaks ile tum git gecmisi
- **Bagimlilik ve Imaj Guvenligi:** pip-audit (SCA), Trivy imaj taramasi,
  Dependabot (pip, Actions, Docker, compose)
- **Tedarik Zinciri:** Action'lar commit SHA ile, araclar surum (ve checksum) ile sabit
- **Guvenli Konteyner:** Multi-stage build, imajda pip yok, sabit UID'li
  non-root kullanici, gunicorn, healthcheck ve her build'de smoke test
- **Anlik Bildirim:** Discord/Slack webhook ile uyari sistemi
- **Egitim Odakli:** Zafiyetli ve guvenli kod yan yana karsilastirma

## Teknoloji Stack'i

| Teknoloji | Amac |
|-----------|------|
| Python/Flask + gunicorn | Web API (zafiyetli + guvenli surum) |
| Docker | Konteynerizasyon |
| GitHub Actions | CI/CD otomasyon |
| Semgrep | Statik kod analizi (SAST) |
| gitleaks | Secret taramasi |
| pip-audit | Bagimlilik zafiyet taramasi (SCA) |
| Trivy / hadolint | Imaj zafiyet taramasi / Dockerfile lint |
| Webhook | Discord/Slack bildirim |

## Proje Yapisi

```
security-cicd-pipeline/
├── app/
│   ├── vulnerable/    # Kasitli zafiyetli kod (demo - ASLA deploy edilmez)
│   └── secure/        # Guvenli uretim kodu (guvenlik kapisindan gecen)
├── semgrep/
│   ├── custom/        # Ozel Semgrep kurallari
│   ├── tests/         # Kural birim testleri (semgrep --test)
│   ├── expected-vulnerable-findings.json  # Kural dogrulama beklentileri
│   └── rules/         # Hazir kural setleri referansi
├── .github/
│   ├── workflows/     # CI/CD pipeline (guvenlik kapisi)
│   └── dependabot.yml # Otomatik bagimlilik guncelleme
├── docker/            # Dockerfile ve compose
├── notifications/     # Webhook bildirim sistemi
├── tests/             # Birim, guvenlik ve entegrasyon testleri
├── scripts/           # Kurulum, tarama, smoke test ve kapi script'leri
└── docs/              # Dokumantasyon
```

## Onemli Notlar

- `app/vulnerable/` klasoru **kasitli olarak** zafiyet icerir; Semgrep kurallarinin
  calistigini kanitlamak icin kullanilir. Docker imajina dahil edilmez
  (`.dockerignore`) ve guvenlik kapisi taramasina girmez. `debug=True` ile
  calistigi icin varsayilan olarak sadece `127.0.0.1`'e bind edilir.
- `.env` dosyasi gitignore'dadir ve asla commit edilmemelidir; sablon icin
  `.env.example` dosyasina bakin.
- Zafiyetli koddaki AWS anahtarlari AWS'nin resmi dokumantasyon ornekleridir,
  gercek degildir. `semgrep/tests/` altindaki tum credential'lar da sahtedir.

## Dokumantasyon

- [Mimari](docs/ARCHITECTURE.md) - Sistem mimarisi ve akis diyagrami
- [Kurulum](docs/SETUP_GUIDE.md) - Adim adim kurulum rehberi
- [Guvenlik Kurallari](docs/SECURITY_RULES.md) - Semgrep kural aciklamalari
- [Katkida Bulunma](docs/CONTRIBUTING.md) - Gelistirme rehberi

## Lisans

[MIT](LICENSE)

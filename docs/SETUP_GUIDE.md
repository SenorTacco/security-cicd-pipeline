# Kurulum Rehberi

## On Kosullar

- Python 3.14 (CI ve Docker imaji ile ayni surum)
- Docker & Docker Compose
- GitHub hesabi
- Discord veya Slack hesabi (webhook icin)

## Adim Adim Kurulum

### 1. Repo'yu klonla

```bash
git clone <repo-url>
cd security-cicd-pipeline
```

### 2. Otomatik kurulum

```bash
bash scripts/setup.sh
```

Script bagimliliklari kurar ve `.env` yoksa `.env.example`'dan, rastgele bir
`API_SECRET_KEY` ile olusturur.

### 3. Ortam degiskenlerini kontrol et

```bash
# .env dosyasini duzenle ve gercek degerleri gir
```

`API_SECRET_KEY` **zorunludur**. Tanimli degilse veya `.env.example`'daki yer
tutucu degerde birakildiysa uygulama baslamaz. Elle uretmek icin:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 4. Discord/Slack Webhook URL'ini al

**Discord:**
1. Sunucunda bir kanal ac (orn: `#guvenlik-uyarilari`)
2. Kanal Ayarlari > Entegrasyonlar > Webhook Olustur
3. Webhook URL'ini kopyala

**Slack:**
1. https://api.slack.com/apps adresine git
2. "Create New App" > "From Scratch"
3. "Incoming Webhooks" > Aktif et
4. "Add New Webhook to Workspace" > Kanal sec

### 5. GitHub Secrets'a webhook URL'ini ekle

Repository Settings > Secrets and variables > Actions:
- `DISCORD_WEBHOOK_URL`: Discord webhook URL'i
- `SLACK_WEBHOOK_URL`: (opsiyonel) Slack webhook URL'i

### 6. (Onerilen) Deploy onayi

Pipeline'daki deploy job'u `production` environment'ini kullanir.
Repository Settings > Environments > `production` altinda "Required reviewers"
eklerseniz deploy, onay verilmeden calismaz.

### 7. Ilk push ve pipeline testi

```bash
git checkout -b ilk-deneme
git push -u origin ilk-deneme
```

Bir pull request acip GitHub Actions sekmesinden pipeline'in calistigini izle.

## Lokal Gelistirme

Tum komutlar **repo kokunden** calistirilir (uygulamalar Python paketidir).

### Uygulamayi calistirma

```bash
# Guvenli versiyon (gelistirme sunucusu, 127.0.0.1:5000)
python -m app.secure.app

# Zafiyetli versiyon (sadece test icin; debug=True, sadece 127.0.0.1)
python -m app.vulnerable.app
```

### Semgrep taramasi yapma

```bash
bash scripts/run_local_scan.sh
```

CI ile ayni adimlari calistirir: kural birim testleri, zafiyetli kodda
beklenen bulgular ve uretim kodu icin guvenlik kapisi.

### Testleri calistirma

```bash
pytest                      # tum testler (semgrep kurulu degilse ilgili testler atlanir)
pytest -m "not semgrep"     # hizli: semgrep gerektiren testler haric
pytest --cov                # coverage raporu ve %90 esik kontrolu
```

### Docker ile calistirma

```bash
docker build -t secure-api:latest -f docker/Dockerfile .
docker run -p 5000:5000 -e API_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" secure-api:latest

# Imaji CI'daki gibi dogrula
bash scripts/smoke_test.sh secure-api:latest
```

veya compose ile (`API_SECRET_KEY` `.env` dosyasindan okunur):

```bash
docker compose -f docker/docker-compose.yml up --build api
```

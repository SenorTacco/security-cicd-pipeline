# Self-Verifying Secure CI/CD Pipeline

[![Security Pipeline](https://github.com/SenorTacco/security-cicd-pipeline/actions/workflows/security-pipeline.yml/badge.svg)](https://github.com/SenorTacco/security-cicd-pipeline/actions/workflows/security-pipeline.yml)

> Türkçe sürüm için: [README.tr.md](README.tr.md)

A CI/CD pipeline with automated security gates that prevent developers from
shipping vulnerable code to production — and that proves its own security
rules still work on every push.

## How It Works

Whenever a developer pushes code, the following checks run on GitHub Actions:

| Job | Purpose | On Failure |
|-----|---------|------------|
| **Security Gate** | Production code (`app/secure/`, `notifications/`, `scripts/`) is scanned with Semgrep; fails on any ERROR finding **or scan error** (fail-closed) | Deploy is blocked |
| **Rule Verification** | Each custom rule's unit tests run with `semgrep --test`, and the intentionally vulnerable demo code (`app/vulnerable/`) must trigger **every expected rule** | The rule set is considered broken and the pipeline stops |
| **Secret Scan** | The entire git history is scanned with gitleaks | Pipeline stops |
| **Tests** | Unit, security and integration tests with pytest + coverage threshold (90%) | Pipeline stops |
| **Dependency Audit** | Dependencies are checked for known CVEs with pip-audit | Pipeline stops |
| **Docker Build** | hadolint -> build -> Trivy image scan -> container smoke test | Deploy is blocked |
| **Deploy** | Runs only on `main`, through the `production` environment | - |
| **Failure Alert** | If **any** job above fails, an alert is sent to Discord/Slack | - |

This way the pipeline not only protects the production code, but also
verifies on every push that its own security rules are still effective.

## Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/SenorTacco/security-cicd-pipeline.git
cd security-cicd-pipeline

# 2. Run the setup script (dependencies + .env with a random API_SECRET_KEY)
bash scripts/setup.sh

# 3. Run the secure API (from the repository root)
python -m app.secure.app

# 4. Watch the demo
bash scripts/demo.sh
```

`API_SECRET_KEY` is **required**: if it is missing, the app refuses to start
instead of silently running with a default key.

For detailed setup instructions (webhooks, GitHub Secrets, etc.) see the
[Setup Guide](docs/SETUP_GUIDE.md).

## API

| Endpoint | Description |
|----------|-------------|
| `GET /` | Health/status check |
| `GET /api/user?username=<name>` | User lookup. `username`: `[A-Za-z0-9_]{1,32}`. Response: `{"users": [{"id": 1, "username": "admin", "email": "admin@example.com"}]}` |
| `POST /api/ping` `{"host": "<name/IP>"}` | Sends a single ping. Internal / loopback / link-local (cloud metadata) targets are rejected with `403`. Responses: `200` success, `400` invalid input, `403` forbidden target, `502` host did not respond, `504` timeout |

All error responses are JSON (`{"error": "..."}`) and every response carries
security headers (CSP, X-Frame-Options, X-Content-Type-Options, ...).

## Features

- **Static Analysis:** SQL injection (taint analysis), command injection,
  insecure deserialization and hard-coded secret detection with Semgrep
- **Self-Verification:** `ruleid`/`ok` unit tests for every custom rule and
  per-rule expected findings on the vulnerable demo code
- **Secret Scanning:** Full git history with gitleaks
- **Dependency & Image Security:** pip-audit (SCA), Trivy image scanning,
  Dependabot (pip, Actions, Docker, compose)
- **Supply Chain:** Actions pinned by commit SHA, tools pinned by version (and checksum)
- **Hardened Container:** Multi-stage build, no pip in the image, fixed-UID
  non-root user, gunicorn, healthcheck and a smoke test on every build
- **Instant Notifications:** Discord/Slack alerts via webhooks
- **Education-Focused:** Vulnerable and secure implementations side by side

## Tech Stack

| Technology | Purpose |
|------------|---------|
| Python/Flask + gunicorn | Web API (vulnerable + secure versions) |
| Docker | Containerization |
| GitHub Actions | CI/CD automation |
| Semgrep | Static application security testing (SAST) |
| gitleaks | Secret scanning |
| pip-audit | Dependency vulnerability scanning (SCA) |
| Trivy / hadolint | Image vulnerability scanning / Dockerfile linting |
| Webhooks | Discord/Slack notifications |

## Project Structure

```
security-cicd-pipeline/
├── app/
│   ├── vulnerable/    # Intentionally vulnerable code (demo - NEVER deployed)
│   └── secure/        # Secure production code (passes the security gate)
├── semgrep/
│   ├── custom/        # Custom Semgrep rules
│   ├── tests/         # Rule unit tests (semgrep --test)
│   ├── expected-vulnerable-findings.json  # Rule verification expectations
│   └── rules/         # Reference for the registry rule sets
├── .github/
│   ├── workflows/     # CI/CD pipeline (security gate)
│   └── dependabot.yml # Automated dependency updates
├── docker/            # Dockerfile and compose
├── notifications/     # Webhook notification system
├── tests/             # Unit, security and integration tests
├── scripts/           # Setup, scan, smoke test and gate scripts
└── docs/              # Documentation
```

## Important Notes

- The `app/vulnerable/` directory contains vulnerabilities **on purpose**; it
  exists to prove that the Semgrep rules work. It is excluded from the Docker
  image (`.dockerignore`) and is not part of the security gate scan. Because
  it runs with `debug=True`, it binds to `127.0.0.1` by default.
- The `.env` file is gitignored and must never be committed; see
  `.env.example` for the template.
- The AWS keys in the vulnerable code are the official AWS documentation
  examples — they are not real credentials. All credentials under
  `semgrep/tests/` are fake as well.

## Documentation

- [Architecture](docs/ARCHITECTURE.md) - System architecture and flow diagram
- [Setup Guide](docs/SETUP_GUIDE.md) - Step-by-step installation
- [Security Rules](docs/SECURITY_RULES.md) - Semgrep rule explanations
- [Contributing](docs/CONTRIBUTING.md) - Development guide

Note: the in-code comments and the documents above are written in Turkish.

## License

[MIT](LICENSE)

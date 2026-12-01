# Advanced Browser Farm Management Platform

A standalone, modular, production-ready **Browser Farm Management Platform** built with **Python, Django, Playwright, Celery, Redis, PostgreSQL, and Docker**.

Designed for **high-fidelity browser compatibility testing**, **tracking-link & redirect verification**, and **authorized bot-detection evaluation** across desktop, emulated mobile, and cellular gateway networks.

## Modular 12-App Architecture

- `apps.core` — Authentication, RBAC, Audit Logs, System Settings, SSRF Protection, Fernet Credential Encryption, and Internal Authenticated APIs.
- `apps.browser_profiles` — Browser Configuration Engine with compatibility validation, desktop/mobile presets, and immutable version history.
- `apps.browser_manager` — Isolated browser sessions, persistent profiles, tabs, navigation history, screenshots, console logs, failed requests, and crash recovery.
- `apps.browser_workers` — Independent worker node registration, heartbeats, and real-time CPU/RAM telemetry.
- `apps.automation` — Event-driven Playwright workflow execution engine.
- `apps.proxy_manager` — Manual proxy inventory (HTTP/HTTPS/SOCKS5), encrypted passwords, health probes, and CSV import/export.
- `apps.proxy_providers` — External commercial proxy provider adapters (Webshare, BrightData, Oxylabs, Smartproxy, Generic REST).
- `apps.mobile_gateways` — Self-hosted Android/SIM & USB cellular modem gateways (MTN, Airtel, Glo, 9mobile) with Reverse SSH and WireGuard provisioning behind CGNAT.
- `apps.network_manager` — Centralized Proxy Allocation Engine (Manual, Group, Lowest-Latency, Round-Robin, concurrency locking, strict failure reporting with no silent fallback).
- `apps.link_monitor` — Single and bulk tracking-link verification (redirect chains, DNS resolution timing, SSL cert validation, load times).
- `apps.detection_lab` — Authorized Bot-Detection Laboratory evaluating observable automation indicators, configuration contradictions, and network reputation signals with risk scoring.
- `apps.monitoring` — Host hardware metrics and alert management.

## Quick Start (Local Development)

```bash
# 1. Install dependencies
pip install -r requirements.txt
playwright install chromium firefox webkit

# 2. Apply database migrations
python manage.py makemigrations
python manage.py migrate

# 3. Create administrator account
python manage.py createsuperuser

# 4. Run development server
python manage.py runserver
```

## Production Deployment (Docker Compose)

```bash
cp .env.example .env
# Edit .env with strong production secrets
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

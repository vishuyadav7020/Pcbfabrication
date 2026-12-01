# DRPcb

Website for **DRPcb**, a PCB ordering and engineering service in Gurugram. Customers upload Gerbers, get a quote,
pay, and receive boards that DRPcb has DFM-checked, had fabricated by partner fabs, inspected and shipped with a
GST invoice.

| Part | Stack |
|---|---|
| Backend | Django 6.1 + Django REST Framework (`backend/`) |
| Database | MongoDB 8 via the official [django-mongodb-backend](https://github.com/mongodb/django-mongodb-backend) |
| Frontend | React 19 + React Router 8 (prerendered public pages) + Tailwind CSS 4 (`frontend/`) |
| Gerber parsing | `pcbfab` package (`packages/pcbfab/`) |

> **Placeholders:** the company name, GSTIN, address and domain are fake until real details are entered
> (Django admin → Site settings, or edit `shared/catalog-seed.json` before seeding).

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Setup, design system, public pages, legal drafts, contact form | ✅ done |
| 2 | Gerber upload + parsing + preview, pricing engine | next |
| 3 | OTP login, checkout, Razorpay, orders, dashboard, emails | |
| 4 | Admin panel, partner fabs, margin view, rate card editor | |
| 5 | GST invoices, credit notes, CSV export | |
| 6 | SEO, analytics, Playwright E2E | |
| 7 | Docker images, GitHub Actions, deploy to home server | |

## Run locally

Prerequisites: Python 3.12+, Node 22+, Docker (for MongoDB).

```bash
cp .env.example .env

# 1. MongoDB as a single-node replica set
docker run -d --name drpcb-mongo -p 27017:27017 mongo:8.0 --replSet rs0 --bind_ip_all
docker exec drpcb-mongo mongosh --quiet --eval 'rs.initiate({_id:"rs0",members:[{_id:0,host:"localhost:27017"}]})'

# 2. Backend (http://127.0.0.1:8000)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo                    # placeholder business details, capabilities, FAQs
python manage.py createsuperuser              # optional, for /django-admin/
python manage.py runserver

# 3. Frontend (http://localhost:5173, proxies /api to Django)
cd frontend
npm install
npm run dev
```

## Tests

```bash
cd backend && pytest                 # API tests against a real MongoDB (test database is created and dropped)
cd frontend && npm test              # Vitest
cd frontend && npm run typecheck     # TypeScript
cd packages/pcbfab && pip install -e . && pytest
```

## Layout

```
backend/            Django project
  drpcb/            settings, urls, throttles, error handler
  apps/accounts     custom User (email login, role, DPDP consent fields)
  apps/catalog      site settings, capabilities, FAQ, holidays + seed_demo command
  apps/contact      contact form (saved to MongoDB, emailed to admin, rate limited, honeypot)
  mongo_migrations/ migrations for Django's contrib apps with ObjectId keys
frontend/           React app (public pages prerendered to HTML at build time)
packages/pcbfab/    Gerber/Excellon parser, DFM checks (used by the quote engine in Phase 2)
shared/             catalog-seed.json: one source for seed data and frontend fallback content
```

## API (Phase 1)

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health/` | `{"status":"ok","db":"ok"}` |
| GET | `/api/csrf/` | sets the `csrftoken` cookie |
| GET | `/api/site/` | business details |
| GET | `/api/capabilities/` | active capability rows |
| GET | `/api/faqs/` | published FAQs; `?home=1` for home page ones |
| POST | `/api/contact/` | rate limited (`THROTTLE_CONTACT`) |

Errors always come back as `{"error": "<what went wrong and what to do>", "fields": {...}}`.

## Content editing

Until the React admin panel arrives (Phase 4), edit site settings, capabilities, FAQs, holidays and contact messages in
the Django admin at `/django-admin/`. Public pages show prerendered content first, then refresh from the API, so edits
appear without rebuilding the frontend.

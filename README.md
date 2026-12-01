# Tamric PCBs

Website for **Tamric PCBs**, a PCB ordering and engineering service in Gurugram. Customers upload Gerbers, get a quote,
pay, and receive boards that Tamric PCBs has DFM-checked, had fabricated by partner fabs, inspected and shipped with a
GST invoice.

| Part | Stack |
|---|---|
| Backend | Django 6.1 + Django REST Framework (`backend/`) |
| Database | MongoDB 8 via the official [django-mongodb-backend](https://github.com/mongodb/django-mongodb-backend) |
| Frontend | React 19 + React Router 8 (prerendered public pages) + Tailwind CSS 4 (`frontend/`) |
| Gerber parsing | `pcbfab` package (`packages/pcbfab/`) |
| File storage | S3-compatible bucket (SeaweedFS locally; R2/S3 work too) with presigned uploads |
| Board preview | `@tracespace/core`, rendered in the browser |

> **Placeholders:** the company name, GSTIN, address and domain are fake until real details are entered
> (Django admin → Site settings, or edit `shared/catalog-seed.json` before seeding).

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Setup, design system, public pages, legal drafts, contact form | ✅ done |
| 2 | Gerber upload + parsing + preview, pricing engine, saved quotes | ✅ done |
| 3 | OTP login, checkout, Razorpay, orders, dashboard, emails | next |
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

# 2. Object storage (SeaweedFS, S3-compatible). Credentials must match .env.
mkdir -p ~/drpcb-s3 && cat > ~/drpcb-s3/s3.json <<'JSON'
{"identities":[{"name":"drpcb","credentials":[{"accessKey":"drpcb-dev-access","secretKey":"drpcb-dev-secret-key"}],"actions":["Admin","Read","Write","List","Tagging"]}]}
JSON
docker run -d --name drpcb-s3 -p 8333:8333 -v ~/drpcb-s3/s3.json:/etc/s3.json:ro \
  chrislusf/seaweedfs server -dir=/data -s3 -s3.port=8333 -s3.config=/etc/s3.json

# 3. Backend (http://127.0.0.1:8000)
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py ensure_bucket                # create the upload bucket
python manage.py seed_demo                    # placeholder business details, capabilities, FAQs, holidays, rate card
python manage.py createsuperuser              # optional, for /django-admin/
python manage.py runserver

# 4. Frontend (http://localhost:5173, proxies /api to Django and /drpcb-uploads/ to storage)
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
  apps/quotes       uploads, zip safety, Gerber analysis, rate cards, pricing engine, saved quotes
  mongo_migrations/ migrations for Django's contrib apps with ObjectId keys
frontend/           React app (public pages prerendered to HTML at build time)
packages/pcbfab/    Gerber/Excellon parser, DFM checks (used by the quote engine in Phase 2)
shared/             catalog-seed.json: one source for seed data and frontend fallback content
```

## How quoting works

1. The browser asks for an upload slot (`POST /api/uploads/`) and gets a **presigned POST** limited to 25 MB.
2. It posts the ZIP **directly to the bucket** (files never touch the app server's disk) and, in parallel,
   renders a preview locally with tracespace.
3. `POST /api/uploads/<id>/complete/` makes Django fetch the object and extract it safely into a temp dir
   (zip-bomb, path-traversal, symlink and encryption checks in `apps/quotes/zipsafe.py`), then pcbfab detects
   layers, board size (from the outline), holes and the smallest drill. Rejected files are deleted.
4. The spec form is pre-filled from those values; `POST /api/quote/price/` prices it live.
5. `POST /api/quotes/` saves it (valid 7 days). The price is **always recomputed on the server** from the
   stored analysis; the browser's numbers are never trusted. The quote link carries a secret key.

### Pricing engine

`apps/quotes/pricing.py` is a pure function with hand-checked unit tests (`tests/test_pricing.py`):

setup (per lane & layer count) + per-cm² × area × quantity (quantity-break discount) → surcharges (thickness,
2 oz copper, ENIG, mask/silk colour, small drills, electrical test) → minimum order value → markup % (folded into
each line) → shipping by pincode zone and parcel weight → 18% GST → total and price per board. Dispatch dates
skip Sundays and holidays and respect a 14:00 IST cut-off.

Outside the limits (board too large or small, unsupported layers, drill too small, huge quantities) the
customer sees **"Manual quote needed"** instead of a price.

### Rate cards

Prices come from the active **rate card** in MongoDB, never from code. Rate cards are versioned and immutable:
publishing new rates creates a new version, and saved quotes keep the version they were priced with. The seeded
v1 is **PLACEHOLDER** data (`is_placeholder: true`); the quote page shows a "Demo rates" banner and the Django
admin warns until real rates are published. The editor arrives with the React admin in Phase 4; until then:

```python
from apps.quotes.models import RateCard
data = dict(RateCard.active().data, markup_pct=25, is_placeholder=False)
RateCard.publish(data, note="Real rates")
```

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/api/health/` | `{"status":"ok","db":"ok"}` |
| GET | `/api/csrf/` | sets the `csrftoken` cookie |
| GET | `/api/site/` | business details |
| GET | `/api/capabilities/` | active capability rows |
| GET | `/api/faqs/` | published FAQs; `?home=1` for home page ones |
| POST | `/api/contact/` | rate limited (`THROTTLE_CONTACT`) |
| GET | `/api/quote/options/` | form choices, limits, rate-card version and placeholder flag |
| POST | `/api/uploads/` | `{filename, size}` → upload id, secret token, presigned POST (rate limited) |
| POST | `/api/uploads/<id>/complete/` | `{token}` → analysis, or 422 with a friendly error |
| GET | `/api/uploads/<id>/download/?token=` | 5-minute signed download URL |
| POST | `/api/quote/price/` | `{spec, upload_id?, upload_token?}` → live price (rate limited) |
| POST | `/api/quotes/` | save a quote → reference, id, secret key |
| GET | `/api/quotes/<id>/?key=` | saved quote |
| GET | `/api/quotes/<id>/download/?key=` | signed URL for the saved quote's files |

Errors always come back as `{"error": "<what went wrong and what to do>", "fields": {...}}`.

## Content editing

Until the React admin panel arrives (Phase 4), edit site settings, capabilities, FAQs, holidays, contact messages
and view uploads/quotes/rate cards in
the Django admin at `/django-admin/`. Public pages show prerendered content first, then refresh from the API, so edits
appear without rebuilding the frontend.

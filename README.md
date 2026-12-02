# LaminixPCB

Website for **LaminixPCB**, a PCB ordering and engineering service in Gurugram, with an
**FDM and resin 3D printing** service. Customers upload Gerbers, get a quote,
pay, and receive boards that LaminixPCB has DFM-checked, had fabricated by partner fabs, inspected and shipped with a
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
| 3 | OTP login, checkout, orders, customer dashboard | ✅ done |
| 3b | Razorpay payments, transactional emails | later |
| 4 | Admin panel, partner fabs, couriers, margin view, rate card editor, CSV export | ✅ done |
| 5 | GST invoices, credit notes | next |
| 6 | SEO, analytics, Playwright E2E | |
| 7 | Docker images, docker compose, GitHub Actions, deploy to laptop server | ✅ done |

## Deploy

Production runs with **Docker Compose** (nginx + Django + MongoDB + SeaweedFS + Redis, optional Cloudflare Tunnel)
and deploys automatically from GitHub Actions to a self-hosted runner on the server.
Step-by-step guide for a Windows laptop: **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

```bash
cp .env.production.example .env   # set secrets, ADMIN_EMAIL, URLs
docker compose up -d --build      # http://localhost:8080
```

| File | Purpose |
|---|---|
| `docker-compose.yml` | the production stack; only `web` publishes a port |
| `backend/Dockerfile`, `frontend/Dockerfile` | images (non-root backend, health checks) |
| `deploy/nginx/` | routes `/api` to Django and the upload bucket to storage, security headers, caching |
| `.github/workflows/ci.yml` | tests on every push and pull request |
| `.github/workflows/deploy.yml` | on `main`: tests → images to ghcr.io → deploy on the laptop runner |
| `scripts/backup.sh`, `scripts/restore.sh` | database + uploaded files backup and restore |

## Run locally (development)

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
  apps/accounts     custom User, email one-time-code login, DPDP consent, saved addresses, GSTIN validation
  apps/orders       checkout, orders, status workflow + audit log, DFM comments, re-upload, reorder
  apps/staff        admin API (/api/admin/): partner fabs, couriers, ratings, order management, CSV
  apps/catalog      site settings, capabilities, FAQ, holidays + seed_demo command
  apps/contact      contact form (saved to MongoDB, emailed to admin, rate limited, honeypot)
  apps/quotes       uploads, zip safety, Gerber analysis, rate cards, pricing engine, saved quotes
  mongo_migrations/ migrations for Django's contrib apps with ObjectId keys
frontend/           React app (public pages prerendered to HTML at build time)
packages/pcbfab/    Gerber/Excellon parser, DFM checks (used by the quote engine in Phase 2)
shared/             catalog-seed.json: one source for seed data and frontend fallback content
```

## 3D printing service (`/3d-printing`)

Customers upload an **STL (binary/ASCII) or OBJ** (≤ 60 MB). The server measures it (`apps/quotes/mesh.py`,
numpy: ~1 s for a million triangles): size, volume, surface area, triangle count and whether the mesh is
watertight. The browser shows an interactive three.js preview, loaded only on that page.

Pricing (`apps/quotes/print3d.py`, pure function, hand-checked tests) uses the `print3d` section of the rate card:
material per part = volume × (FDM: shell + (1 − shell) × infill; resin: 1) × (1 + support allowance), times the
material rate and layer-height factor; plus setup, finishing %, quantity breaks, minimum order, markup, shipping by
weight and pincode, and GST. Parts bigger than the printer's build volume (in any orientation) go to a manual quote.

| | FDM | Resin |
|---|---|---|
| Materials | PLA, PETG, ABS, TPU | Standard, Tough (ABS-like), Flexible |
| Layer heights | 0.12 / 0.2 / 0.28 mm | 0.05 / 0.025 mm |
| Infill | 15–100 % | solid |
| Build volume | 250 × 250 × 250 mm | 218 × 123 × 250 mm |

All of it (materials, colours, rates, build volumes, finishes) is editable in **Admin → Rate card** (placeholder
numbers until then). 3D quotes share checkout, orders, the dashboard, admin, manual quotes and CSV with PCBs; each
quote/order knows its `service`, and the server describes specs for every page (`services_catalog.py`).
Existing installs get the 3D rate-card section, capabilities and FAQs automatically on the next start
(`seed_demo` only adds what's missing).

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
admin warns until real rates are published in **Admin → Rate card**.

## Accounts, checkout and orders

- **Sign in** with an emailed 6-digit code (no passwords). Codes are hashed, expire after 10 minutes, allow 5
  attempts, and only the newest code works. New accounts must give explicit consent (stored with a version).
  In development the email is printed to the Django console. Real email arrives with the email phase.
- **Checkout** (`/checkout/<quote>`): delivery address (saved addresses offered), optional GSTIN (format +
  checksum, and it must match the billing state because that decides CGST/SGST vs IGST), payment method, notes.
  The price is recomputed on the server with the quote's locked rate card and the delivery pincode; if it
  differs from what the customer saw, the order is refused with the new total so they can confirm. A per-visit
  idempotency key means double-clicks never create two orders. Expired quotes are re-priced with today's rates.
- **Payment:** Razorpay is shown as "coming soon". Until then customers choose *bank transfer / pay later*
  (`PAY_LATER_FOR_ALL`); orders are `payment_status=PENDING` and placeholder bank details are shown.
- **Orders** get numbers like `TP26-00001` from an atomic MongoDB counter, start in `PENDING_DFM`, and lock their
  files. Every status change goes through `apps/orders/workflow.py` and is logged with time and actor.
  Customers can cancel before approval, re-upload fixed files or approve as-is when an order is in `DFM_ISSUES`,
  message the engineer, and reorder (a fresh quote for the same files and specs).
- **Dashboard** (`/account`): orders, saved quotes, profile and addresses; order pages show the timeline,
  DFM notes, history, files, addresses, price and (once set) tracking.

## Admin panel (`/admin`)

Give someone staff access (they then sign in with an emailed code like everyone else):

```bash
python manage.py make_admin you@example.com          # --remove to revoke
```

Every `/api/admin/` endpoint checks the ADMIN role on the server; customers get 403 and see “Staff only”.

| Section | What it does |
|---|---|
| Dashboard | New orders today, awaiting DFM, overdue, unpaid, revenue this month (booked and paid), orders by status, manual quotes and messages waiting, placeholder-rates warning |
| Orders | Filter by status / overdue / unpaid, search, **Export CSV** (formula-injection safe). Order page: move status, preview/download every file revision, DFM comments (customer-visible or internal) with screenshots, partner fab + fab order no. + cost + expected date, mark payment received (with UTR), courier + tracking + actual courier cost, batch quality rating, **margin view** (price excl. GST − fab cost − courier cost; estimates until actuals are entered) |
| Manual quotes | Price “manual quote needed” requests; the customer gets a link to order (shipping and GST added automatically) |
| Customers | Search, approve for pay-later, disable accounts |
| Messages | Contact-form messages, mark handled |
| Partner fabs | Add/edit/remove; lanes served, capabilities, lead time, average quality rating |
| **Couriers** | **Add, edit and remove couriers.** A tracking link template with `{tracking}` gives customers a “Track parcel” button. Removing a courier that orders used hides it instead of deleting, so those orders keep their tracking |
| Rate card | Form editor (prices in ₹), change summary before publishing, advanced JSON, full version history |
| Capabilities, Holidays, FAQ | Edit the public pages and the dispatch-date calendar |
| Business details | Legal name, GSTIN, address, contact and bank details, used across the site |

Workflow rules enforced for staff: an order can't go **into fabrication** without a partner fab and received payment
(unless the customer is approved for pay-later), and can't be **shipped** without a courier and tracking number.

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
| POST | `/api/auth/otp/request/` | `{email}` → emails a code (rate limited per IP and per email) |
| POST | `/api/auth/otp/verify/` | `{email, code, consent}` → signs in (creates the account with consent) |
| GET/PATCH | `/api/auth/me/` | current user / update profile |
| POST | `/api/auth/logout/` | |
| GET/POST | `/api/account/addresses/` | saved addresses (PATCH/DELETE `/<id>/`) |
| GET | `/api/account/quotes/` | the signed-in customer's saved quotes |
| GET | `/api/states/` | states/UTs with GST state codes |
| GET | `/api/checkout/options/?quote_id=&key=` | quote, saved addresses, payment methods |
| POST | `/api/checkout/price/` | `{quote_id, quote_key, pincode}` → final price incl. shipping |
| GET/POST | `/api/orders/` | list / place an order (idempotent) |
| GET | `/api/orders/<ref>/` | order detail |
| POST | `/api/orders/<ref>/cancel/` · `approve/` · `reupload/` · `comments/` · `reorder/` | customer actions |
| POST | `/api/quotes/<id>/refresh/` | re-price an expired quote |
| * | `/api/admin/…` | staff API: `dashboard/`, `orders/`, `orders.csv`, `orders/<ref>/{status,comments,attachments,fab,shipping,payment,rating,files/<id>}/`, `couriers/`, `fabs/`, `capabilities/`, `faqs/`, `holidays/`, `messages/`, `ratecards/`, `quotes/manual/`, `customers/`, `site/` |

Errors always come back as `{"error": "<what went wrong and what to do>", "fields": {...}}`.

## Content editing

Edit everything in the React admin at `/admin`. The Django admin at `/django-admin/` stays available for emergencies
(superusers only). Public pages show prerendered content first, then refresh from the API, so edits appear without
rebuilding the frontend.

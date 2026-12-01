# Deploying LaminixPCB

Target: the Ubuntu 24.04 server `vishuserver@192.168.1.20`, which also runs **Spectacle3D**.
LaminixPCB is a separate Docker Compose project (`laminixpcb`) with its own network, volumes, runner
and Cloudflare Tunnel, so the two sites never touch each other.

```
Visitors ─HTTPS─▶ Cloudflare ══ tunnel (laminixpcb-cloudflared) ══▶ web:80 (nginx)
                                                                    ├─ /api ─▶ backend (Django)
                                                                    └─ /drpcb-uploads ─▶ s3 (SeaweedFS)
                                                          backend ─▶ mongo (own, 512 MB cache), redis
GitHub: push to main ─▶ CI tests ─▶ images to ghcr.io ─▶ runner "laminixpcb" on the server ─▶ compose pull + up
```

| On the server | Spectacle3D (existing) | LaminixPCB |
|---|---|---|
| Folder | (its own) | `~/laminixpcb` (`.env`, `docker-compose.yml`, `scripts/`, `backups/`) |
| Published port | `127.0.0.1:80` | `127.0.0.1:8080` (only `web`; MongoDB/storage/Redis are internal) |
| MongoDB | `spectacle3d-mongo` on `127.0.0.1:27017` | `laminixpcb-mongo-1`, no published port |
| GitHub runner | `~/actions-runner` (repo Spectacle3D) | `~/actions-runner-laminixpcb` (repo pcbfabrication, label `laminixpcb`) |
| Cloudflare Tunnel | `spectacle3d-cloudflared` | `laminixpcb-cloudflared-1` (separate tunnel + token) |
| Images | Docker Hub `vishu7020/spectacle3d-*` | `ghcr.io/vishuyadav7020/laminixpcb-{backend,web}` |

Nothing here needs SSH from outside or open router ports: the runner and the tunnel connect **out**.

---

## 1. Register a second GitHub runner (once, ~3 min)

GitHub → **vishuyadav7020/pcbfabrication → Settings → Actions → Runners → New self-hosted runner →
Linux, x64**. On the server, run GitHub's commands **in a new folder** (keep `~/actions-runner` for
Spectacle3D as it is):

```bash
mkdir ~/actions-runner-laminixpcb && cd ~/actions-runner-laminixpcb
# paste GitHub's "Download" commands here (curl … tar xzf …), then:
./config.sh --url https://github.com/vishuyadav7020/pcbfabrication --token <TOKEN FROM GITHUB PAGE> \
            --name laminix-server --labels laminixpcb --work _work --unattended
sudo ./svc.sh install && sudo ./svc.sh start
```

The runner runs as `vishuserver`, who already uses Docker for Spectacle3D. Check with `docker ps`
(no sudo). The runner should show **Idle** on the GitHub Runners page.

## 2. Create the settings file (once)

```bash
mkdir -p ~/laminixpcb/backups && cd ~/laminixpcb
cat > .env <<EOF
SITE_URL=http://192.168.1.20:8080
HTTP_PORT=8080
HTTP_BIND=0.0.0.0
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=$(openssl rand -base64 48 | tr -d '\n/+=')
DJANGO_ALLOWED_HOSTS=192.168.1.20,localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=http://192.168.1.20:8080,http://localhost:8080
SECURE_COOKIES=0
SECURE_HSTS_SECONDS=0
MONGODB_DB=laminixpcb
LOG_LEVEL=INFO
SEED_ON_START=1
ADMIN_EMAIL=vishu21csu370@gmail.com
S3_PUBLIC_URL=http://192.168.1.20:8080
S3_BUCKET=drpcb-uploads
S3_ACCESS_KEY=laminix-storage
S3_SECRET_KEY=$(openssl rand -base64 32 | tr -d '\n/+=')
EMAIL_HOST=
DEFAULT_FROM_EMAIL=LaminixPCB <no-reply@laminixpcb.example>
ADMIN_NOTIFY_EMAIL=vishu21csu370@gmail.com
PAY_LATER_FOR_ALL=1
CLOUDFLARE_TUNNEL_TOKEN=
IMAGE_PREFIX=ghcr.io/vishuyadav7020/laminixpcb
IMAGE_TAG=latest
EOF
chmod 600 .env
```

This first configuration serves the site on your home network at **http://192.168.1.20:8080** so
you can test it before going public. (All settings are explained in `.env.production.example`.)

## 3. GitHub settings (once)

**Settings → Secrets and variables → Actions → Variables → New repository variable**:

| Name | Value |
|---|---|
| `SITE_URL` | `http://192.168.1.20:8080` for now; later `https://<your domain>` |
| `DEPLOY_DIR` | `~/laminixpcb` (optional, this is the default) |

The `production` environment is created automatically by the first deploy. Optionally add yourself as
a *required reviewer* there to approve each deploy.

## 4. Deploy

Push or merge to **`main`**. **Actions → Deploy** runs:

1. **test**: backend (with a real MongoDB), parser and frontend tests.
2. **images**: builds `laminixpcb-backend` and `laminixpcb-web`, pushes them to ghcr.io tagged `latest`
   and the commit SHA.
3. **deploy** (on the server's runner): copies `docker-compose.yml` and `scripts/` into `~/laminixpcb`,
   pulls the new images, runs `docker compose up -d` and waits for `/api/health/`. It starts the
   tunnel too once `CLOUDFLARE_TUNNEL_TOKEN` is set. If the health check fails, the job fails and shows
   the logs.

On the first start the backend migrates the database, creates the upload bucket, seeds placeholder
content and gives `ADMIN_EMAIL` staff access.

Open **http://192.168.1.20:8080** from any device on your Wi-Fi. To sign in (no email server yet),
enter your email on */login* and read the code on the server:

```bash
cd ~/laminixpcb && docker compose logs backend | grep "sign-in code" | tail -1
```

You'll land in **/admin**. Before real customers: *Business details*, *Rate card*, *Couriers*.

## 5. Go public with HTTPS

1. Add your domain to Cloudflare (the same account as Spectacle3D is fine).
2. **Zero Trust → Networks → Tunnels → Create a tunnel → Cloudflared**, name `laminixpcb`, copy the
   **token**. Under **Public hostname** add your domain → Service **HTTP** `web:80`.
   (`web:80` is the LaminixPCB nginx container, reachable from its own tunnel container.)
3. Edit `~/laminixpcb/.env`:
   ```ini
   SITE_URL=https://laminixpcb.in
   S3_PUBLIC_URL=https://laminixpcb.in
   DJANGO_ALLOWED_HOSTS=laminixpcb.in,www.laminixpcb.in,localhost,127.0.0.1
   DJANGO_CSRF_TRUSTED_ORIGINS=https://laminixpcb.in,https://www.laminixpcb.in
   SECURE_COOKIES=1
   HTTP_BIND=127.0.0.1
   CLOUDFLARE_TUNNEL_TOKEN=<token>
   ```
4. Set the GitHub variable `SITE_URL=https://laminixpcb.in`, then re-run **Actions → Deploy →
   Run workflow** (or push to main).
5. Once HTTPS works well, set `SECURE_HSTS_SECONDS=31536000` and redeploy.

## 6. Backups

```bash
cd ~/laminixpcb && ./scripts/backup.sh
crontab -e     # add:  30 2 * * * cd ~/laminixpcb && ./scripts/backup.sh >> backups/backup.log 2>&1
```

Copy `~/laminixpcb/backups/` off the server regularly (e.g. `scp` to your PC, or rclone to Google Drive).
Restore: `./scripts/restore.sh backups/mongo-….archive.gz backups/files-….tar.gz`.

## 7. Everyday commands (in `~/laminixpcb`)

| Task | Command |
|---|---|
| Status / memory | `docker compose ps` · `docker stats --no-stream` |
| Logs | `docker compose logs -f backend web` |
| Sign-in codes (until email is set up) | `docker compose logs backend \| grep "sign-in code"` |
| Restart | `docker compose restart` |
| Stop / start (data is kept) | `docker compose down` / `docker compose up -d` |
| Make someone staff | `docker compose exec backend python manage.py make_admin name@example.com` |
| Roll back | `IMAGE_TAG=<older sha> docker compose pull backend web && IMAGE_TAG=<older sha> docker compose up -d` |
| Runner status | `cd ~/actions-runner-laminixpcb && sudo ./svc.sh status` |

The images are private packages. Automatic deploys log in by themselves; for a **manual** pull or
rollback, log in once with a GitHub token that has `read:packages`
(GitHub → Settings → Developer settings → Personal access tokens):
`echo <token> | docker login ghcr.io -u vishuyadav7020 --password-stdin`.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| Deploy job stuck at "Waiting for a runner" | Runner not registered with label `laminixpcb`, or stopped (`sudo ./svc.sh status`). |
| Deploy fails: `.env is missing` | Do step 2. |
| Upload fails / no board preview | `S3_PUBLIC_URL` must equal the address in the browser bar exactly. |
| Signed out immediately / CSRF error | Over `http://` use `SECURE_COOKIES=0`; over `https://` use `1`. The address must be in `DJANGO_CSRF_TRUSTED_ORIGINS`. |
| "Bad Request (400)" | Add the host to `DJANGO_ALLOWED_HOSTS`. |
| Can't open http://192.168.1.20:8080 | `HTTP_BIND=0.0.0.0` in `.env`, then `docker compose up -d`; if `ufw` is active: `sudo ufw allow 8080/tcp`. |

## 9. Security checklist

- [ ] `.env` has fresh random secrets and `chmod 600`; never committed.
- [ ] Public via the tunnel: `SECURE_COOKIES=1`, `HTTP_BIND=127.0.0.1` (and close any `ufw` 8080 rule).
- [ ] Only `web` publishes a port; MongoDB, storage and Redis are internal.
- [ ] Nightly backups copied off the server; a restore tried once.
- [ ] Placeholder business/bank details, rate card and courier links replaced in */admin*.

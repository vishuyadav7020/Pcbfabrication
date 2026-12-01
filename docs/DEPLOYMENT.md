# Deploying LaminixPCB on your laptop server

This guide takes a Windows laptop (e.g. an HP) from nothing to a live, auto-updating website.
Linux laptops follow the same steps, minus the WSL part.

```
Visitors ──HTTPS──▶ Cloudflare (your domain) ══ tunnel ══▶ laptop: docker compose
                                                            web (nginx) → backend (Django)
                                                                        → mongo, s3 (files), redis
GitHub: push to main ─▶ tests ─▶ build images (ghcr.io) ─▶ runner on the laptop pulls & restarts
```

Nothing on your home network has to be opened: the Cloudflare Tunnel and the GitHub runner both
connect **out** from the laptop.

---

## 0. What you need

- The laptop, plugged in, **never sleeping** (Windows: Settings → System → Power → *Screen and
  sleep*: "Never" when plugged in; also set *lid close* to "Do nothing" in Control Panel → Power Options).
- 8 GB RAM or more and ~20 GB free disk.
- A GitHub account with access to `vishuyadav7020/pcbfabrication`.
- For a public website: a domain (e.g. `laminixpcb.in`) and a free Cloudflare account. You can skip
  this and test on your own network first.

## 1. Install Docker and Ubuntu (one time, ~20 minutes)

1. **WSL with Ubuntu**: open *PowerShell as Administrator* and run:
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
   Restart when asked, then open **Ubuntu** from the Start menu and create a Linux user + password.
2. **Docker Desktop**: install from docker.com. In Docker Desktop → Settings:
   - *General*: tick **Start Docker Desktop when you sign in** and **Use the WSL 2 based engine**.
   - *Resources → WSL integration*: turn on **Ubuntu-24.04**.
3. In the Ubuntu window, check it works:
   ```bash
   docker run --rm hello-world
   ```

> Everything below is typed in the **Ubuntu** window, not PowerShell.

## 2. First start (test it on the laptop)

```bash
sudo apt-get update && sudo apt-get install -y git python3
git clone https://github.com/vishuyadav7020/pcbfabrication.git ~/pcbfabrication-src
cd ~/pcbfabrication-src
git checkout main          # or drpcb-website until it is merged

mkdir -p ~/laminixpcb
cp docker-compose.yml ~/laminixpcb/
cp -r scripts ~/laminixpcb/
cp .env.production.example ~/laminixpcb/.env
```

Edit `~/laminixpcb/.env` (`nano ~/laminixpcb/.env`, save with Ctrl+O, exit with Ctrl+X):

| Setting | Value |
|---|---|
| `DJANGO_SECRET_KEY` | output of `python3 -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `S3_SECRET_KEY` | output of `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `ADMIN_EMAIL` | your email, which gets the staff (admin) account |
| everything else | leave as is for now (site at `http://localhost:8080`) |

Build the two images from the source (first time takes a few minutes), then start everything from
the deploy folder:

```bash
cd ~/pcbfabrication-src
docker compose --env-file ~/laminixpcb/.env build      # makes the backend and web images locally

cd ~/laminixpcb
docker compose up -d --no-build
docker compose ps                                       # all five services should become "healthy"
```

(Once automatic deploys are set up (step 4), GitHub builds the images and you never need the build step.)

Open **http://localhost:8080** in Chrome on the laptop. To sign in (no email server yet), click
*Sign in*, enter your `ADMIN_EMAIL`, then read the code from the log:

```bash
docker compose --project-directory ~/laminixpcb logs backend | grep "sign-in code"
```

You'll land in **/admin**. Before real customers: enter your real details in *Business details*,
your rates in *Rate card*, and the couriers' tracking links in *Couriers*.

**Other devices on your Wi-Fi:** find the laptop's IP (`ipconfig` in PowerShell, e.g. `192.168.1.20`).
For phones to work, put that address in `.env`:
`SITE_URL=http://192.168.1.20:8080`, `S3_PUBLIC_URL=http://192.168.1.20:8080`, add `192.168.1.20` to
`DJANGO_ALLOWED_HOSTS` and `http://192.168.1.20:8080` to `DJANGO_CSRF_TRUSTED_ORIGINS`, then
`docker compose --project-directory ~/laminixpcb up -d`. Windows may ask to allow Docker through the firewall.

## 3. Go public with HTTPS (Cloudflare Tunnel)

1. Buy the domain and add it to Cloudflare (Cloudflare shows the two nameservers to set at your registrar).
2. Cloudflare dashboard → **Zero Trust → Networks → Tunnels → Create a tunnel** → *Cloudflared* →
   name it `laminixpcb`. On the install screen, **copy the token** (the long string after `--token`).
   You don't need to install anything; Docker runs it.
3. In the tunnel's **Public hostname** tab add:
   - Subdomain *(empty)*, Domain `laminixpcb.in`, Service **HTTP** → `web:80`
   - (optional) Subdomain `www`, same service.
4. Update `~/laminixpcb/.env`:
   ```ini
   SITE_URL=https://laminixpcb.in
   S3_PUBLIC_URL=https://laminixpcb.in
   DJANGO_ALLOWED_HOSTS=laminixpcb.in,www.laminixpcb.in,localhost
   DJANGO_CSRF_TRUSTED_ORIGINS=https://laminixpcb.in,https://www.laminixpcb.in
   SECURE_COOKIES=1
   HTTP_BIND=127.0.0.1           # only the tunnel (and the laptop) can reach the site
   CLOUDFLARE_TUNNEL_TOKEN=<paste the token>
   ```
5. Restart with the tunnel:
   ```bash
   docker compose --project-directory ~/laminixpcb --profile tunnel up -d
   ```
6. Open https://laminixpcb.in. Once you're happy it stays on HTTPS, set `SECURE_HSTS_SECONDS=31536000`.

## 4. Automatic deploys from GitHub

After this, merging into `main` updates the live site by itself.

1. **Repository variables**: GitHub → repo → *Settings → Secrets and variables → Actions → Variables*:
   - `SITE_URL` = `https://laminixpcb.in` (or `http://localhost:8080` while testing)
   - `DEPLOY_DIR` = `~/laminixpcb`
2. **Environment**: *Settings → Environments → New environment* → `production`. Optional: add yourself
   as a *required reviewer* to approve each deploy.
3. **Runner on the laptop**: *Settings → Actions → Runners → New self-hosted runner* → **Linux, x64**.
   In the Ubuntu window, run the commands GitHub shows (download, then `./config.sh …`). When
   `config.sh` asks for **labels**, type `laminixpcb`. Then install it as a service so it survives reboots:
   ```bash
   sudo ./svc.sh install && sudo ./svc.sh start
   ```
   (WSL needs systemd for services: if `svc.sh` complains, run
   `echo -e "[boot]\nsystemd=true" | sudo tee /etc/wsl.conf`, then `wsl --shutdown` in PowerShell and reopen Ubuntu.)
4. Let the runner use Docker: `sudo usermod -aG docker $USER`, then restart the runner service.
5. Push or merge to `main` → **Actions** tab → *Deploy*: `test` → `images` → `deploy`. The deploy job
   copies the latest `docker-compose.yml`, pulls the new images (tagged with the commit), restarts and
   waits until `/api/health/` is OK. If anything fails, the old containers keep running.

The images are private packages under your GitHub account; the workflow's built-in token can both push
and pull them, so no extra passwords are needed.

**Make WSL start with Windows** (so the runner and containers come back after a reboot): Docker Desktop
starts the containers itself (they use `restart: unless-stopped`). For the runner, create a Windows
*Task Scheduler* task "At log on" running `wsl.exe -d Ubuntu-24.04 -u root service actions.runner.* start`,
or simply keep the Ubuntu window open.

## 5. Backups

```bash
cd ~/laminixpcb && ./scripts/backup.sh        # writes backups/mongo-….archive.gz and files-….tar.gz
```

Schedule it nightly at 02:30 with `crontab -e`:

```
30 2 * * * cd ~/laminixpcb && ./scripts/backup.sh >> backups/backup.log 2>&1
```

Copy `~/laminixpcb/backups` off the laptop regularly (Windows path:
`\\wsl$\Ubuntu-24.04\home\<you>\laminixpcb\backups`, e.g. into Google Drive). Restore with:

```bash
./scripts/restore.sh backups/mongo-YYYYmmdd-HHMMSS.archive.gz backups/files-YYYYmmdd-HHMMSS.tar.gz
```

## 6. Everyday commands

Run from `~/laminixpcb`:

| Task | Command |
|---|---|
| Status | `docker compose ps` |
| Logs (live) | `docker compose logs -f backend web` |
| Sign-in codes (until email is set up) | `docker compose logs backend \| grep "sign-in code"` |
| Restart | `docker compose restart` |
| Stop / start | `docker compose down` / `docker compose up -d` (data is kept in Docker volumes) |
| Make someone staff | `docker compose exec backend python manage.py make_admin name@example.com` |
| Django admin (emergencies) | create a superuser: `docker compose exec backend python manage.py createsuperuser`, then `/django-admin/` |
| Roll back to an earlier version | `IMAGE_TAG=<older commit sha> docker compose pull backend web && IMAGE_TAG=<older commit sha> docker compose up -d` |

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| Upload says "Upload failed" or preview missing | `S3_PUBLIC_URL` must be exactly the address in the browser bar (scheme, host and port). |
| Can't stay signed in / "CSRF" errors | Over plain `http://` set `SECURE_COOKIES=0`; over `https://` set it to `1`. The address must be in `DJANGO_CSRF_TRUSTED_ORIGINS`. |
| "Bad Request (400)" | Add the host name to `DJANGO_ALLOWED_HOSTS`. |
| A service is "unhealthy" | `docker compose logs <service>`; most often a typo in `.env`. |
| Deploy job waits forever for a runner | The laptop is off/asleep or the runner service stopped (`sudo ./svc.sh status`). |
| No sign-in email arrives | Expected until email is configured: read the code from the logs (above). |

## 8. Security checklist

- [ ] Strong `DJANGO_SECRET_KEY` and `S3_SECRET_KEY`; `.env` never committed or shared.
- [ ] `SECURE_COOKIES=1` and `HTTP_BIND=127.0.0.1` once public through the tunnel.
- [ ] Only `web` publishes a port; MongoDB, storage and Redis are internal to Docker.
- [ ] Windows updates on, laptop disk encryption (BitLocker) on.
- [ ] Nightly backups copied off the laptop, and a restore tried once.
- [ ] Placeholder business details, bank details and rate card replaced in */admin*.

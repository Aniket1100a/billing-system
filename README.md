# Shop Billing, Inventory & Dues System

A full-stack billing system for local shops, built with:

- **Frontend:** React, TypeScript, Vite, Tailwind CSS
- **Backend:** Django 6, Django REST Framework, SimpleJWT
- **Local database:** SQLite
- **Cloud database:** Neon PostgreSQL
- **Cloud sync server:** Render + Gunicorn
- **Cloud synchronization:** local-first, record-based push/pull API
- **Payments:** customer and supplier ledger support
- **Printing:** browser-based bill and ledger printing

The owner can operate the application on a local Windows laptop while offline. When internet is available, synchronization uploads local changes to the cloud and downloads cloud changes.

## Features

- Owner and staff login
- Owner PIN protection
- Login attempt and PIN attempt lockouts
- Billing and sales
- Customer management and customer dues
- Customer ledger and print/export
- Stock and product management
- Multi-unit products: Piece, Roll, Box, Bundle, Carton, and configured units
- Stock movements and weighted average cost
- Low-stock and out-of-stock filters
- Top five low/out-of-stock products on Home
- Purchases and supplier dues
- Supplier ledger and print/export
- Supplier payments with FIFO purchase allocation
- Customer payments with FIFO bill allocation
- Sales returns
- Daily and monthly sales summary
- Stock valuation and due summaries
- JSON backup export and password-confirmed restore
- Automatic local/cloud synchronization
- Sync status and pending/conflict indicators

## Repository Structure

```text
billing-system/
├── backend/
│   ├── apps/
│   │   ├── accounts/          Authentication, users, PIN, settings, reset, backup
│   │   ├── billing/           Customers, bills, payments, returns
│   │   ├── inventory/         Products, stock, suppliers, purchases
│   │   ├── reports/           Owner report APIs
│   │   └── sync/              Outbox, cloud push/pull, conflicts, device state
│   ├── config/                Django settings and URLs
│   ├── manage.py
│   ├── requirements.txt
│   ├── db.sqlite3             Local development/offline database
│   └── .env                   Local secret and sync configuration
├── frontend/
│   ├── src/
│   │   ├── components/        Layout, print, UI components
│   │   └── pages/             Billing, stock, purchases, ledgers, settings
│   ├── vite.config.ts         Local API proxy configuration
│   └── package.json
├── neon.ts                    Neon project configuration
├── .env.local                 Neon-generated environment variables
├── start.bat                  Desktop launcher
├── start.ps1                  PowerShell launcher
└── README.md
```

Sensitive files are ignored by Git:

- `backend/.env`
- `.env.local`
- `.neon`
- `backend/db.sqlite3`
- `backend/.venv/`
- `frontend/node_modules/`

Never commit database passwords, Django secrets, JWT secrets, or synchronization tokens.

## Local Development on Windows

### 1. Backend setup

Open PowerShell:

```powershell
cd E:\billing-system\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

The backend is available at:

```text
http://127.0.0.1:8000
```

The Django admin is available at:

```text
http://127.0.0.1:8000/admin/
```

The first superuser becomes an owner account. Staff accounts can be created from Django admin with an appropriate role.

### 2. Frontend setup

Open a second terminal:

```powershell
cd E:\billing-system\frontend
npm install
npm run dev
```

The frontend is available at:

```text
http://localhost:5173
```

Vite proxies `/api` requests to:

```text
http://127.0.0.1:8000
```

### 3. Owner PIN

After login:

1. Open Reports.
2. Set the owner PIN.
3. Reports remain protected by the four-to-six-digit PIN and owner role.

## Backend Environment

Create `backend/.env` for an owner laptop:

```dotenv
DEPLOYMENT_MODE=local
APP_DATABASE_URL=sqlite:///db.sqlite3

SYNC_CLOUD_URL=https://billing-system-3pn2.onrender.com
SYNC_CLOUD_TOKEN=replace-with-the-same-token-used-on-render
SYNC_DEVICE_ID=laptop-01
SYNC_INTERVAL_SECONDS=300

DJANGO_DEBUG=1
DJANGO_SECRET_KEY=replace-with-a-long-random-laptop-secret
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_SSL_REDIRECT=0
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Generate a Django secret or sync token:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Use a distinct secret for every laptop. The sync token must be identical across the laptop and Render cloud server.

Give every laptop a unique device ID:

```text
laptop-01
laptop-02
laptop-03
```

## Database Modes

### Local/offline mode

Set:

```dotenv
DEPLOYMENT_MODE=local
APP_DATABASE_URL=sqlite:///db.sqlite3
```

Django reads SQLite at:

```text
backend/db.sqlite3
```

The laptop is usable with no internet connection.

### Cloud mode

For the Render Django server, set:

```dotenv
DEPLOYMENT_MODE=cloud
DATABASE_URL=postgresql://...neon.tech/neondb?sslmode=require
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<render-django-secret>
DJANGO_ALLOWED_HOSTS=billing-system-3pn2.onrender.com
SYNC_CLOUD_TOKEN=<shared-sync-token>
SYNC_DEVICE_ID=cloud-master
SYNC_INTERVAL_SECONDS=300
CORS_ALLOWED_ORIGINS=https://billing-system-3pn2.onrender.com
DJANGO_SSL_REDIRECT=1
```

Never use the local laptop SQLite database as the cloud server database.

## Neon PostgreSQL Setup

Neon supplies the cloud database.

1. Create or open a Neon project.
2. Open the production branch.
3. Enable connection pooling.
4. Copy the pooled PostgreSQL connection string.
5. Set it as Render's `DATABASE_URL`.
6. Deploy the Django backend.
7. Run migrations through the Render build command.

Neon connection variables are normally stored in:

```text
.env.local
```

That file is Git-ignored.

The project can use Neon directly in cloud deployment mode, but local owner operation should remain SQLite/offline-first.

## Render Backend Deployment

The application is deployed with:

- **Repository:** GitHub repository
- **Branch:** `main`
- **Runtime:** Python
- **Root directory:** `backend`
- **Region:** US East or the nearest available region
- **Database:** Neon PostgreSQL
- **Server:** Gunicorn

Render build command:

```text
pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
```

Render start command:

```text
gunicorn config.wsgi:application
```

Required Render environment variables:

```text
DEPLOYMENT_MODE=cloud
DATABASE_URL=<Neon pooled PostgreSQL URL>
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=<cloud Django secret>
DJANGO_ALLOWED_HOSTS=billing-system-3pn2.onrender.com
SYNC_CLOUD_TOKEN=<same shared sync token>
SYNC_DEVICE_ID=cloud-master
SYNC_INTERVAL_SECONDS=300
DJANGO_SSL_REDIRECT=1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Render will provide a URL like:

```text
https://billing-system-3pn2.onrender.com
```

Important public endpoints:

```text
/                    Health response
/admin/              Django admin
/api/auth/           Login and shop settings
/api/inventory/      Inventory and supplier APIs
/api/billing/        Billing and customer APIs
/api/reports/        Owner report APIs
/api/sync/           Push, pull, and status APIs
```

Render free web services can spin down after inactivity. The first request after inactivity may take time to wake the server.

## Cloud Synchronization

### Data fields

Synchronized business models include:

- A globally unique `sync_id`
- `sync_version`
- `sync_updated_at`
- `deleted_at` for soft deletion
- `source_device`

Financial records are append-oriented. Bills and purchases use cancellation fields instead of ordinary destructive deletion.

### Sync outbox

Every local change creates or updates an entry in `SyncOutbox`.

Outbox states:

- `PENDING`: waiting to upload
- `FAILED`: upload was rejected or the cloud was unreachable
- `SENT`: accepted by the cloud
- `CONFLICT`: manual resolution is required

### Automatic sync loop

Django starts a daemon thread that:

1. Attempts synchronization immediately during startup.
2. Repeats every `SYNC_INTERVAL_SECONDS`, normally 300 seconds.
3. Pushes pending local records.
4. Pulls cloud changes newer than the local checkpoint.
5. Records push/pull timestamps.
6. Records failures in `SyncDevice.last_error`.

Synchronization does not block normal billing or inventory operations.

### Sync endpoints

The cloud backend exposes:

```text
POST /api/sync/push/
POST /api/sync/pull/
GET  /api/sync/status/
```

Push and pull require:

```text
X-Sync-Token: <shared-token>
```

The status endpoint is read-only and accessible without JWT authentication for the UI indicator.

### Manual sync command

For testing or recovery:

```powershell
cd E:\billing-system\backend
.\.venv\Scripts\python.exe manage.py run_sync
```

The command pushes pending records first, then pulls cloud records.

### Conflict handling

If two sources produce different data for the same sync record:

- A `SyncConflict` record is created.
- Both payload versions are retained.
- The UI reports **Conflict needs review**.
- The unresolved conflict count is returned by `/api/sync/status/`.

Start conflict resolution manually until a complete UI conflict manager is added.

## Installing on an Owner Laptop

### Option 1: Development-style local installation

Install once:

```powershell
cd E:\billing-system-main\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate

cd E:\billing-system-main\frontend
npm install
npm run build
```

Create `backend/.env` using the local environment example.

Normal owner use:

```powershell
cd E:\billing-system-main
start.bat
```

The launcher starts:

- Django on `http://127.0.0.1:8000`
- Vite on `http://localhost:5173`
- Browser at `http://localhost:5173`

Keep both processes running.

### Desktop launcher

Create `Start-Shop-Billing.bat`:

```bat
@echo off
cd /d E:\billing-system-main

start "Django Backend" cmd /k "cd /d E:\billing-system-main\backend && .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload"
start "Frontend" cmd /k "cd /d E:\billing-system-main\frontend && npm run dev"

timeout /t 5 /nobreak >nul
start "" http://localhost:5173/
```

Create a Desktop shortcut to this batch file.

For automatic startup after login:

1. Press `Win + R`.
2. Enter `shell:startup`.
3. Put a shortcut to `Start-Shop-Billing.bat` in the Startup folder.

### Browser shortcut

Optional Chrome app shortcut:

```text
chrome.exe --app=http://localhost:5173/
```

## Owner Offline Workflow

The owner laptop remains fully operational while offline:

- Login
- Billing
- Stock changes
- Purchases
- Supplier/customer payments
- Returns
- Ledgers
- Printing
- Reports

The cloud is not consulted for each billing operation.

If internet or Render is unavailable:

1. Django writes to local SQLite.
2. Sync records enter the outbox.
3. Billing continues without interruption.
4. Synchronization retries automatically after internet returns.
5. Pending records remain in `SyncOutbox`.

Do not delete `backend/db.sqlite3` while using the app.

## JSON Backup and Restore

Owner Settings contains **Backup & Restore**.

### Export

1. Open Settings.
2. Select Export JSON Backup.
3. Save the downloaded JSON file.
4. Store a copy externally or on USB storage.

The export includes:

- Shop settings
- Categories
- Customers
- Suppliers
- Products
- Purchases and purchase items
- Bills and bill items
- Payments and allocations
- Supplier payments and allocations
- Stock movements
- Sales returns and return items

The export uses the format:

```json
{
  "format": "shop-billing-backup",
  "version": 1,
  "exported_at": "ISO timestamp",
  "record_count": 123,
  "records": []
}
```

### Import

1. Open Settings.
2. Select a valid backup JSON file.
3. Enter the login password.
4. Confirm Import & Replace Data.

Import is protected as an owner action and replaces current business data transactionally.

Before importing:

- Export the current database.
- Verify the backup filename and format.
- Avoid importing over live cloud-synchronized data unless it is the intended restore operation.

## Database Backup

For additional local recovery:

- Export JSON backup regularly.
- Copy `backend/db.sqlite3` while Django is stopped.
- Store cloud and USB backups in separate locations.
- Test restoring both recovery methods periodically.

Do not copy SQLite while write operations are active unless using a database-safe backup process.

## Running Tests

Backend tests:

```powershell
cd E:\billing-system\backend
.\.venv\Scripts\python.exe manage.py test
```

Migration check:

```powershell
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py check
```

Frontend build:

```powershell
cd E:\billing-system\frontend
npm run build
```

## Production Static Files

Django uses WhiteNoise for deployed static files.

Build command should collect static assets:

```text
python manage.py collectstatic --noinput
```

Static configuration uses Django 6's `STORAGES` setting and WhiteNoise compressed manifest storage.

The React frontend is also independently deployable as a static application.

## Local HTTP versus Cloud HTTPS

Owner laptop:

```text
DEPLOYMENT_MODE=local
DJANGO_DEBUG=1
DJANGO_SSL_REDIRECT=0
```

Use:

```text
http://localhost:5173
http://127.0.0.1:8000
```

Cloud Render:

```text
DEPLOYMENT_MODE=cloud
DJANGO_DEBUG=0
DJANGO_SSL_REDIRECT=1
```

Use the HTTPS Render URL. Never send `https://127.0.0.1:8000` requests to Django's local development HTTP server.

The HTTPS/TLS request errors seen in Django's local log mean an HTTPS client attempted to connect to a port running plain HTTP. They are not Django login failures when HTTP login requests return `200`.

## Security Recommendations

- Replace every exposed secret immediately if credentials were shared publicly.
- Rotate Neon database passwords after accidental display.
- Use a unique Django secret on the cloud server.
- Use a unique Django secret per owner laptop.
- Keep the sync token equal across only the laptop and its cloud backend.
- Use owner roles and PIN for protected reports/settings.
- Keep `.env`, `.env.local`, `.neon`, and database files out of Git.
- Use HTTPS for Render and Neon connections.
- Enable Neon database SSL.
- Restrict the Render sync token in environment variables.
- Restrict Django allowed hosts in production.
- Enable database backups and retention in Neon.

## Troubleshooting

### Frontend says Cannot reach server

Check:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8000
```

Start Django:

```powershell
cd E:\billing-system-main\backend
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Start Vite:

```powershell
cd E:\billing-system-main\frontend
npm run dev
```

### Login fails

- Verify Django is running on port `8000`.
- Open `http://127.0.0.1:8000/api/auth/me/` only for API reachability.
- Verify the login account exists.
- Check lockout or failed password status.
- Create or reset users through Django admin.

### Sync unavailable

Check:

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/sync/status/"
```

Expected fields:

```text
cloud_configured: true
pending: 0
failed: 0
conflicts: 0
```

If cloud configured is false:

- Set `SYNC_CLOUD_URL`.
- Set `SYNC_CLOUD_TOKEN`.
- Set `SYNC_DEVICE_ID`.
- Restart Django.

### Pending records remain

Run:

```powershell
cd E:\billing-system-main\backend
.\.venv\Scripts\python.exe manage.py run_sync
```

If it fails:

- Verify Render is live.
- Verify the sync token matches Render.
- Verify internet access.
- Check `last_error` in SyncDevice.
- Open Render logs.

### Cloud health check

```text
https://billing-system-3pn2.onrender.com/
```

Expected JSON:

```json
{
  "status": "ok",
  "service": "billing-system"
}
```

### PostgreSQL password authentication failed

- Neon password was reset or changed.
- Render `DATABASE_URL` contains an outdated password.
- `.env.local` contains an outdated password.
- Copy a fresh pooled Neon connection string.
- Restart or redeploy Django.

### Static files missing

Run:

```powershell
cd E:\billing-system-main\backend
.\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

Confirm WhiteNoise is installed and the static directory exists.

### Django says HTTPS while accessing HTTP

Set owner laptop `.env`:

```dotenv
DEPLOYMENT_MODE=local
DJANGO_DEBUG=1
DJANGO_SSL_REDIRECT=0
```

Restart Django and use:

```text
http://127.0.0.1:8000
http://localhost:5173
```

## Git Workflow

Before pushing:

```powershell
cd E:\billing-system
git status
git diff --check
git add .
git commit -m "Describe the change"
git push origin main
```

Never commit secrets or local database files. Verify ignore rules:

```powershell
git check-ignore backend/.env backend/db.sqlite3 .env.local .neon
```

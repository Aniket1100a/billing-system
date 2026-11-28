# Shop Billing, Inventory & Dues System

Django + DRF backend (`backend/`) and React + TypeScript + Vite + Tailwind frontend (`frontend/`).

## Run it (local development)

**Backend**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser        # this user becomes the OWNER
python manage.py runserver              # http://127.0.0.1:8000
```

**Frontend** (second terminal)
```bash
cd frontend
npm install
npm run dev                             # http://localhost:5173  (proxies /api to Django)
```

Log in with the owner you created. Open **Reports** once to set your Owner PIN (4-6 digits).
Staff users can be created in the Django admin (`/admin/`) with Role = STAFF until the Settings screen arrives in Phase 6.

**Tests:** `cd backend && python manage.py test`

## Moving to PostgreSQL later
Set an environment variable and run `migrate`; no code change is needed:
```
DATABASE_URL=postgres://user:password@host:5432/dbname
```
(then `pip install "psycopg[binary]"`). Also set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS` for production.

## Project layout
```
backend/
  config/            settings, urls
  apps/accounts/     User (roles, lockout, Owner PIN), ShopSettings, auth + PIN endpoints
  apps/inventory/    Category, Product (multi-unit), StockMovement, Supplier, Purchase
  apps/billing/      Customer, Bill, BillItem, Payment, PaymentAllocation, SalesReturn
  apps/reports/      PIN-locked owner reports (Phase 5)
frontend/src/        api.ts, auth.tsx, components/, pages/
```

## Phase status
- [x] Phase 1: scaffolding, all models, JWT auth + Owner PIN, Product/Category/Customer/Supplier CRUD, low-stock alerts, Login / Home / Stock / Reports lock screens
- [x] Phase 2: Purchases + Stock Adjustment (WAC)
- [ ] Phase 3: Billing engine, A4 PDF, WhatsApp link
- [ ] Phase 4: Dues (FIFO), returns
- [ ] Phase 5: Owner reports
- [ ] Phase 6: Excel import, Settings, staff roles UI, PostgreSQL config

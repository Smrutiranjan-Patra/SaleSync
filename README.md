# SaleSync

**Sales & inventory, always in sync.** A web app for managing products, customers, sales orders and stock, with a manager approval workflow and email notifications.

**Stack:** React 19 (Vite) · FastAPI · Python 3.12 · SQLAlchemy 2 · Alembic · MySQL 8.4 · Docker Compose

## Live demo

| | URL |
|---|---|
| **Web app** | https://devsalessync.netlify.app |
| API documentation (Swagger) | https://salesync-api.onrender.com/docs |
| API health check | https://salesync-api.onrender.com/api/health |

Sign in with any of the [demo accounts](#demo-accounts), e.g. **manager@example.com / Manager@123**.

- **Available until 15 January 2027** (00:00 IST); after that the site shows "This demo has ended".
- **The first visit can take up to a minute.** The backend runs on Render's free plan and sleeps when idle.
- **Emails are not delivered** in the live demo, because Render's free plan blocks outgoing email. Each attempt is still recorded in the app's **Email log**. Email works in the local Docker setup.

> **Installing or testing the app? Start with [SETUP.md](SETUP.md).** It's a step-by-step guide covering prerequisites, one-command setup, demo logins, a 3-minute test walkthrough, start/stop commands and troubleshooting.
>
> **Putting it online?** See [DEPLOY.md](DEPLOY.md) for the frontend on Netlify, the API on Render, MySQL on Aiven and email through Gmail.

![Dashboard](docs/dashboard.png)

---

## Run it

The only requirement is **Docker** (Docker Desktop on macOS/Windows, or Docker Engine + Compose on Linux). The setup script checks for it and offers to install it.

### One-time setup

| macOS / Linux | Windows (PowerShell) |
|---|---|
| `./setup.sh` | `powershell -ExecutionPolicy Bypass -File .\setup.ps1` |

The setup script:

1. Checks that Docker is installed, offering to install it (Homebrew on macOS, Docker's official script on Linux, winget on Windows), and starts Docker if it isn't running.
2. Creates `.env` from `.env.example` and generates a random `JWT_SECRET`.
3. Checks that ports 3000, 8000, 8025 and 3307 are free. If one is busy, it picks the next free port and saves it to `.env`.
4. Builds the images, starts all services and waits until the API and web app answer.
5. Prints the URLs and demo logins.

Add `--with-tests` (or `-WithTests` on Windows) to also run the test suite. Running setup again is safe: it keeps your existing `.env` and data.

### Start and stop

| Command (macOS / Linux) | Windows | What it does |
|---|---|---|
| `./app.sh start` | `.\app.ps1 start` | Start all services and wait until ready |
| `./app.sh stop` | `.\app.ps1 stop` | Stop all services (data is kept) |
| `./app.sh restart` | `.\app.ps1 restart` | Stop, then start |
| `./app.sh status` | `.\app.ps1 status` | Show service state and URLs |
| `./app.sh logs [service]` | `.\app.ps1 logs [service]` | Follow logs (`frontend`, `backend`, `db`, `mailpit`) |
| `./app.sh test` | `.\app.ps1 test` | Run the automated tests |
| `./app.sh rebuild` | `.\app.ps1 rebuild` | Rebuild after code changes, then start |
| `./app.sh reset` | `.\app.ps1 reset` | Delete all data and start fresh with demo data (asks first) |

If PowerShell blocks the `.ps1` scripts, run them as `powershell -ExecutionPolicy Bypass -File .\app.ps1 start`.

Without the scripts, the equivalent is `cp .env.example .env` (set `JWT_SECRET`), then `docker compose up --build`.

These are the default URLs (setup prints the actual ones if it changed a port):

| What | URL |
|---|---|
| Web app | http://localhost:3000 |
| API docs (Swagger) | http://localhost:8000/docs |
| Email inbox (Mailpit) | http://localhost:8025 |

On first start the backend waits for MySQL, applies migrations and loads demo data.

### Demo accounts

| Role | Email | Password | Can do |
|---|---|---|---|
| Admin | admin@example.com | Admin@123 | Everything, including user management |
| Manager | manager@example.com | Manager@123 | Approve/reject orders, manage products and stock |
| Sales | sales@example.com | Sales@123 | Customers, create and track their own orders |
| Sales | sales2@example.com | Sales@123 | Second sales user, for testing visibility |

### Run the tests

```bash
./app.sh test                            # or: docker compose run --rm backend pytest
```

The tests use a separate `sales_test` database (created by `docker/mysql/init/01-test-database.sh`), so they never touch demo data.

### Try the approval workflow

1. Sign in as **sales** and create an order for 2 × Business Laptop (₹1,37,000). It goes to *Pending approval* and the stock is reserved.
2. Open **Mailpit** at http://localhost:8025 to see the "Approval required" email sent to the manager.
3. Sign in as **manager**, open **Approvals**, and approve or reject (a reason is required to reject).
4. Mailpit now shows the decision email to the sales user. Stock, the order timeline and the dashboard all update.
5. An order of ₹50,000 or less (e.g. 3 keyboards) completes immediately and deducts stock.

### Reset everything

```bash
./app.sh reset              # or: docker compose down -v  (removes the database volume)
```

---

## Features

- **Authentication:** JWT bearer tokens, bcrypt password hashes, role-based access (admin / manager / sales) enforced in the API and reflected in the UI.
- **Products:** create, edit, deactivate, search; stock adjustments with a required reason; full stock movement history.
- **Customers:** create, edit, search, deactivate.
- **Sales orders:** multi-line orders with live totals, a stock check and an approval notice while you type; status filters and search.
- **Approval workflow:** orders above `APPROVAL_THRESHOLD` (default ₹50,000) reserve stock and wait for a manager. Approve, reject or cancel, with a timeline on each order.
- **Email:** managers are emailed when approval is needed, and the creator is emailed the decision. Every email is recorded in an email log, with failures included.
- **Dashboard:** total sales, orders by status, pending approvals, approve/reject counts, sales for the last 7 days, inventory value, low-stock list and recent orders. Sales users see only their own figures.

---

## Architecture

```
┌──────────────┐  /api   ┌────────────────────────────┐        ┌──────────┐
│ React (Vite) │───────▶ │ FastAPI                    │──SQL──▶│ MySQL 8  │
│ served by    │  nginx  │  api/       thin routers   │        └──────────┘
│ nginx :3000  │  proxy  │  services/  business logic │──SMTP─▶┌──────────┐
└──────────────┘         │  models / schemas          │        │ Mailpit  │
                         └────────────────────────────┘        └──────────┘
```

```
backend/
  app/
    core/        config, database session, security (JWT/bcrypt), errors, dependencies
    api/         routers: auth, users, customers, products, orders, approvals, dashboard
    services/    order_service, inventory_service, email_service, dashboard_service
    models.py    SQLAlchemy models
    schemas.py   Pydantic request/response models and validation
    seed.py      demo data
  alembic/       migrations
  tests/         pytest suite (runs against MySQL)
frontend/
  src/
    api/         axios client, token handling, error messages
    auth/        auth context (login, session restore, roles)
    components/  layout, modal, badges, pagination, toasts, approval dialog
    pages/       Login, Dashboard, Orders, NewOrder, OrderDetail, Approvals,
                 Products, Customers, Users, Emails
```

Routers only parse input, check roles and call services. All business rules live in `services/`.

### Order lifecycle

```
                    total ≤ threshold
  create order ───────────────────────────▶ COMPLETED   (stock deducted)
       │
       │ total > threshold
       ▼
  PENDING_APPROVAL  (stock reserved, managers emailed)
       ├── manager approves ──▶ COMPLETED  (reservation turned into deduction, creator emailed)
       ├── manager rejects  ──▶ REJECTED   (reservation released, creator emailed)
       └── creator cancels  ──▶ CANCELLED  (reservation released)
```

Rules:
- Validation on create: the customer is active; products exist, are active and appear only once; quantities are positive; there is enough **available** stock (in stock − reserved).
- Prices always come from the database, never from the client. Each order line stores a price snapshot.
- Nobody can approve or reject an order they created. Managers and admins can approve. Approval emails go to the active managers, or to the admins if there are none.
- Only pending orders can be decided or cancelled. A second decision gets `409 Conflict`.

### Transactions and concurrency

- Each operation (create, approve, reject, cancel, stock adjustment) is **one database transaction**, so it either fully happens or not at all.
- Product rows are locked with `SELECT … FOR UPDATE` **in ascending id order**, so concurrent orders cannot oversell and cannot deadlock each other. The order row is locked before a decision, so two managers cannot both decide it.
- MySQL `CHECK` constraints (`stock_qty >= 0`, `reserved_qty <= stock_qty`, …) are a final safety net.
- Tests cover two users racing for the last units, and an approve racing a reject.

### Email

Emails are sent by FastAPI background tasks **after** the transaction commits, so a slow or failing SMTP server never blocks or rolls back an order. Each attempt is written to `email_logs` with SENT/FAILED status and the error, and is visible in the app's **Email log** page and on each order. Docker sends mail to Mailpit. To use a real provider, change the `SMTP_*` values in `.env` (a Gmail example is in `.env.example`).

### Error format

Every error has the same shape:

```json
{ "code": "insufficient_stock", "message": "Not enough stock for: Ultrabook 13\" (available 8).", "details": [ … ] }
```

| Status | When |
|---|---|
| 400 | Invalid references (inactive customer/product) |
| 401 | Missing, invalid or expired token |
| 403 | Role not allowed, self-approval |
| 404 | Not found, or not visible to you |
| 409 | Not enough stock, duplicate SKU/email, order not in the right state |
| 422 | Field validation (`details` lists each field and message) |

---

## Database

| Table | Purpose |
|---|---|
| `users` | Accounts with role and active flag |
| `customers` | Customer master data (unique email) |
| `products` | SKU (unique), price, `stock_qty`, `reserved_qty`, `reorder_level` |
| `orders` | Order number, customer, creator, status, total, `completed_at` |
| `order_items` | Product, quantity, unit price snapshot, line total |
| `approvals` | One row per order that needed approval: status, decided by/at, comment |
| `stock_movements` | Audit trail of every physical stock change (opening, adjustment, sale) with balance after |
| `email_logs` | Every notification attempt and its result |

Money uses `DECIMAL`, never floats. Products and customers that have orders are **deactivated instead of deleted**, so history stays intact. The schema is managed by Alembic (`backend/alembic/versions`).

## API summary

All endpoints are under `/api/v1` and need a bearer token, except login. Full interactive docs are at `/docs`.

| Method & path | Who |
|---|---|
| `POST /auth/login`, `GET /auth/me`, `GET /config` | anyone / signed in |
| `GET/POST /customers`, `GET/PATCH /customers/{id}` | all roles |
| `DELETE /customers/{id}` | manager, admin |
| `GET /products`, `GET /products/{id}`, `GET /products/{id}/movements` | all roles |
| `POST/PATCH/DELETE /products…`, `POST /products/{id}/stock-adjustments` | manager, admin |
| `GET/POST /orders`, `GET /orders/{id}`, `POST /orders/{id}/cancel` | all roles (sales see only their own) |
| `GET /approvals?status=`, `POST /approvals/{id}/approve`, `POST /approvals/{id}/reject` | manager, admin |
| `GET /emails` | manager, admin |
| `GET /dashboard` | all roles |
| `GET/POST /users`, `PATCH /users/{id}` | admin |

Lists support `page`, `page_size` (max 100) and `search` where relevant.

## Configuration

All settings come from `.env` (see `.env.example`): database credentials, `JWT_SECRET`, token lifetime, `APPROVAL_THRESHOLD`, `CURRENCY`, `SMTP_*`, `FRONTEND_URL` (used for links in emails), and the host ports, which you can change if something else uses 3000/8000/8025/3307.

## Local development without Docker (optional)

```bash
# backend: needs a MySQL server; point DATABASE_URL at it
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=mysql+pymysql://app:app_password@localhost:3307/sales
alembic upgrade head && python -m app.seed && uvicorn app.main:app --reload

# frontend: proxies /api to localhost:8000
cd frontend && npm install && npm run dev     # http://localhost:5173
```

## Design decisions

- **Reserve stock when approval is pending, deduct it on approval.** The goods cannot be sold to someone else while a manager decides, and the books only change once the sale is final.
- **Threshold is "strictly above".** An order exactly at the limit completes immediately.
- **Timestamps are stored in UTC** and shown in the viewer's time zone.
- **Sales users see only their own orders and dashboard figures.** Managers and admins see everything.
- **Every stock change is auditable** through `stock_movements`. Stock cannot be edited directly, only adjusted with a reason.

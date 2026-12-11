# SaleSync — Setup Guide

How to install and run **SaleSync**, the sales & inventory management system, on your computer. No programming knowledge is needed. It takes about 10 minutes, mostly waiting for downloads on the first run.

---

## 1. What you need

| | Requirement |
|---|---|
| Operating system | macOS 12+, Windows 10/11 (64-bit), or Linux |
| Memory / disk | 4 GB RAM free, about 3 GB of disk space |
| Internet | Needed for the first setup only (downloads about 1 GB) |
| Docker | **Docker Desktop** (macOS/Windows) or **Docker Engine** (Linux). The setup script can install it for you. |

You do **not** need Python, Node.js or MySQL. Everything runs inside Docker.

> **Windows only:** Docker Desktop needs WSL 2. If Docker Desktop asks you to enable or update WSL, accept and restart Windows.

---

## 2. Get the project

Either unzip the project folder you were given, or clone it:

```bash
git clone <repository-url> salesync
cd salesync
```

Open a terminal **in the project folder** (the folder that contains `setup.sh` and `setup.ps1`):

- **macOS:** open *Terminal*, type `cd `, drag the folder into the window, and press Enter.
- **Windows:** open the folder in File Explorer, click the address bar, type `powershell` and press Enter.
- **Linux:** right-click the folder and choose *Open in Terminal*.

---

## 3. Run the setup (once)

### macOS / Linux

```bash
./setup.sh
```

If you see `permission denied`, run `chmod +x setup.sh app.sh` first, then try again.

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

### What happens

The script prints each step as it goes:

```
==> Checking Docker
  ✔ Docker installed
  ✔ Docker engine is running
==> Configuring .env
  ✔ Created .env from .env.example
  ✔ Generated a random JWT_SECRET
  ✔ Ports: app 3000, API 8000, mail 8025, MySQL 3307
==> Building images (first run downloads ~1 GB and takes a few minutes)
==> Starting services
  ✔ API is up
  ✔ web app is up

Setup complete.
  Web app        http://localhost:3000
  ...
```

- **If Docker is not installed,** the script offers to install it. Answer `y`. On Windows, start Docker Desktop once after it installs (restart if asked), then run `setup.ps1` again. On Linux, if it says you were added to the `docker` group, log out and back in, then run `./setup.sh` again.
- **If a port is already in use** (for example, another app on port 3000), the script automatically picks the next free one. **Use the URLs printed at the end.**
- To also run the automated tests, add `--with-tests` (macOS/Linux) or `-WithTests` (Windows).

Running the setup again is always safe: it keeps your settings and data.

---

## 4. Open the application

| What | Default URL | Used for |
|---|---|---|
| **Web app** | http://localhost:3000 | The application itself |
| **Email inbox** (Mailpit) | http://localhost:8025 | Shows every email the app sends |
| API docs (Swagger) | http://localhost:8000/docs | For testing the API directly |

> Emails are **not** sent to real mailboxes. They are all caught by the local Mailpit inbox, so you can test freely.

### Demo accounts

The login page shows these accounts; click one to fill in the form.

| Role | Email | Password | What they can do |
|---|---|---|---|
| Admin | admin@example.com | Admin@123 | Everything, including managing users |
| Manager | manager@example.com | Manager@123 | Approve or reject orders, manage products and stock |
| Sales | sales@example.com | Sales@123 | Manage customers, create orders, see their own orders |
| Sales | sales2@example.com | Sales@123 | A second sales user, to check that users can't see each other's orders |

---

## 5. Quick check: is it working?

Follow these steps to test the main workflow in about 3 minutes:

1. Sign in as **Sales**. Click **+ New order**, choose any customer, and add **2 × Business Laptop 14"** (₹1,37,000).
   A yellow notice says the order needs manager approval. Click **Submit for approval**. The order shows **Pending approval**.
2. Open the **Email inbox** (http://localhost:8025). You should see *"Approval required: order SO-…"* sent to the manager.
3. Sign out and sign in as **Manager**. Open **Approvals** and click **Approve** (or **Reject**, which requires a reason).
4. Check the **Email inbox** again: the sales user received *"Order SO-… was approved"*.
5. Open **Products & stock**: Business Laptop stock went from 25 to 23. The **Dashboard** shows the sale.
6. As Sales, create a small order (for example, 3 × Mechanical Keyboard). It completes immediately without approval.

Other things worth trying:

| Try this | Expected result |
|---|---|
| Order more units than are available | Blocked, with "Not enough stock" |
| As Manager, create a large order and try to approve it yourself | Not allowed; another manager or an admin must approve it |
| Approve an order, then try to reject it | Blocked: "not awaiting approval" |
| As Sales, open the Approvals or Users page | "Not allowed" |
| Cancel a pending order (as its creator) | Reserved stock is released |
| Products → **Adjust stock**, then **History** | Every change is listed with who made it and why |

---

## 6. Everyday commands

Run these from the project folder.

| macOS / Linux | Windows | What it does |
|---|---|---|
| `./app.sh start` | `.\app.ps1 start` | Start the application |
| `./app.sh stop` | `.\app.ps1 stop` | Stop it (your data is kept) |
| `./app.sh restart` | `.\app.ps1 restart` | Restart |
| `./app.sh status` | `.\app.ps1 status` | Show what is running, plus the URLs |
| `./app.sh logs` | `.\app.ps1 logs` | Show live logs (Ctrl+C to exit). Add `backend`, `frontend`, `db` or `mailpit` for one service |
| `./app.sh test` | `.\app.ps1 test` | Run the automated tests |
| `./app.sh rebuild` | `.\app.ps1 rebuild` | Apply code changes you received |
| `./app.sh reset` | `.\app.ps1 reset` | **Delete all data** and start again with demo data (asks first) |

On Windows, if the scripts are blocked, prefix them: `powershell -ExecutionPolicy Bypass -File .\app.ps1 start`.

After restarting your computer, start Docker Desktop (if it doesn't start on its own), then run `start`.

---

## 7. Troubleshooting

| Problem | What to do |
|---|---|
| `Docker is not running` | Open Docker Desktop and wait until it says *Running*, then retry. On Linux: `sudo systemctl start docker`. |
| `permission denied` running `./setup.sh` | `chmod +x setup.sh app.sh` |
| `permission denied ... docker.sock` (Linux) | Log out and back in (you were added to the `docker` group), or run `sudo usermod -aG docker $USER` first. |
| Windows: "running scripts is disabled on this system" | Use `powershell -ExecutionPolicy Bypass -File .\setup.ps1` |
| The page doesn't load | Run `status`. Make sure you are using the URL printed by setup, which may not be 3000. Wait 30 seconds after `start`. |
| "The API did not start" | Run `logs backend` and `logs db`. On the very first start MySQL needs about 30–60 seconds; run `start` again. |
| Build fails with a network or timeout error | Check your internet connection (and proxy/VPN), then run setup again. |
| No emails in the inbox | Only orders **above ₹50,000** and approve/reject decisions send emails. Check **Email log** in the app (as Manager or Admin) to see each email and whether it was delivered. |
| Forgot a password / data is messed up | `reset` restores all demo data. |
| Docker Desktop uses too much memory | Run `stop` when you aren't testing. |

If you are still stuck, send the output of `./app.sh status` and `./app.sh logs backend` (or the `.ps1` equivalents) to the development team.

---

## 8. Settings (optional)

Settings are in the `.env` file in the project folder (created by setup). Edit it with any text editor, then run `restart`.

| Setting | Default | Meaning |
|---|---|---|
| `APPROVAL_THRESHOLD` | `50000` | Orders **above** this amount need manager approval |
| `FRONTEND_PORT`, `BACKEND_PORT`, `MAILPIT_UI_PORT`, `MYSQL_HOST_PORT` | 3000, 8000, 8025, 3307 | Ports on your computer |
| `SMTP_*` | Mailpit | Email server. To send real email (e.g. Gmail), see the comments in `.env.example` |

---

## 9. Uninstall

```bash
./app.sh reset                     # or: docker compose down -v   (removes containers and data)
docker image prune -a              # optional: frees the downloaded images
```

Then delete the project folder. Uninstall Docker Desktop separately if you no longer need it.

---

For architecture, business rules, database design and the API, see [README.md](README.md).

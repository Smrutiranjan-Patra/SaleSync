# Deploying SaleSync (Netlify + Render + Aiven + Gmail)

This guide puts SaleSync online using free plans. Plan for about 45 minutes the first time.

## How the pieces fit

Netlify only serves static websites, so it cannot run the Python API or MySQL. Each part goes where it can run:

```
 Browser ──▶ Netlify  (React frontend)        https://salesync.netlify.app
    │
    └──────▶ Render   (FastAPI backend)       https://salesync-api.onrender.com
                │
                ├──▶ Aiven  (MySQL database)
                └──▶ Gmail  (sends the emails over SMTP)
```

| Service | What it runs | Plan | Config in this repo |
|---|---|---|---|
| Netlify | React frontend | Free | `netlify.toml` |
| Render | FastAPI backend (Docker) | Free | `render.yaml` |
| Aiven | MySQL 8 | Free | — |
| Gmail | SMTP email | Free (about 500 emails/day) | — |

**Limits of the free plans:**
- **The Render free backend sleeps** after about 15 minutes without traffic. The next visit wakes it, which takes about a minute; the sign-in page tells the user it's waking up.
- Free plans are for demos and testing. Check each provider's current limits before using this for real business data.

You will collect several values along the way. Keep them in a note:

| Value | From step |
|---|---|
| `DATABASE_URL` | 2 (Aiven) |
| `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | 3 (Gmail) |
| Render URL, e.g. `https://salesync-api.onrender.com` | 4 (Render) |
| Netlify URL, e.g. `https://salesync.netlify.app` | 5 (Netlify) |

---

## Step 1: Push the code to GitHub

Render and Netlify deploy straight from GitHub, and redeploy automatically on every push to `main`.

```bash
git add -A
git commit -m "Add deployment configuration"
git push origin main
```

Check that `netlify.toml` and `render.yaml` are visible in the repository on github.com.

> `.env` is in `.gitignore` and is **never** pushed. Production settings are entered in the Render and Netlify dashboards instead.

---

## Step 2: Create the MySQL database (Aiven)

1. Sign up at https://aiven.io (GitHub or Google sign-in works).
2. Click **Create service** → **MySQL**.
3. Choose the **Free** plan and a region close to your users (for India, pick a Singapore or Mumbai region if offered). Name it `salesync-db`.
4. Click **Create service** and wait until the status is **Running** (a few minutes).
5. On the service **Overview** page, find **Connection information** and note the **Host**, **Port**, **User** (`avnadmin`), **Password** and **Database** (`defaultdb`).
6. Build your `DATABASE_URL` like this:

   ```
   mysql+pymysql://avnadmin:PASSWORD@HOST:PORT/defaultdb
   ```

   For example: `mysql+pymysql://avnadmin:AVNS_abc123@salesync-db-you.a.aivencloud.com:12345/defaultdb`

   - Use `mysql+pymysql://` at the start, not `mysql://`.
   - Do **not** add `?ssl-mode=REQUIRED`. Encryption is turned on by the `DB_SSL=true` setting instead.
   - If the password contains `@ : / ? # %`, URL-encode those characters (`@` → `%40`, `#` → `%23`, `/` → `%2F`, `%` → `%25`).

The tables are created automatically when the backend first starts. You don't need to run any SQL.

---

## Step 3: Set up email (Gmail)

The app sends email over SMTP, so an ordinary Gmail account works. It's free and allows about 500 emails a day. Emails are sent from your own Gmail address.

1. **Turn on 2-Step Verification** for the Google account: https://myaccount.google.com → **Security** → **2-Step Verification**. Google requires this before it lets you create app passwords.
2. **Create an app password:** go to https://myaccount.google.com/apppasswords, enter the name `SaleSync` and click **Create**. Google shows a 16-character password **once**. Copy it and remove the spaces.
3. Your values for step 4:

   | Key | Value |
   |---|---|
   | `SMTP_USER` | your Gmail address, e.g. `you@gmail.com` |
   | `SMTP_PASSWORD` | the 16-character app password, without spaces |
   | `SMTP_FROM` | `SaleSync <you@gmail.com>` (the same Gmail address) |

The server settings (`smtp.gmail.com`, port `587`, TLS) are already in `render.yaml`.

> The app password gives full access to sending mail from that account. Enter it only in Render's dashboard, never in the repository. If it leaks, delete it at https://myaccount.google.com/apppasswords and create a new one.

> **Using another provider?** Any SMTP service works (Brevo, Mailjet, your own domain's mail server). Change `SMTP_HOST`, `SMTP_PORT` and the three values above in Render → **Environment**.

---

## Step 4: Deploy the backend (Render)

1. Sign up at https://render.com with your GitHub account.
2. Click **New** → **Blueprint**, connect GitHub if asked, and select the **SaleSync** repository. Render reads `render.yaml` and shows a service called **salesync-api**.
3. Fill in the values it asks for:

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | From step 2 |
   | `CORS_ORIGINS` | `https://example.com` **for now**; you'll replace it in step 6 |
   | `FRONTEND_URL` | `https://example.com` **for now**; replaced in step 6 |
   | `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | From step 3 |
   | `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_PASSWORD` | Leave empty while `SEED_DEMO_DATA` is `true` (see [Demo data vs. real use](#demo-data-vs-real-use)) |

   `JWT_SECRET` is generated automatically.
4. Click **Apply**. The first build takes about 5–10 minutes.
5. Open the service's **Logs**. A healthy start looks like:

   ```
   Database is ready.
   Running upgrade  -> 0001, Initial schema
   Seeded demo data: 4 users, 10 products, 5 customers.
   Uvicorn running on http://0.0.0.0:10000
   ```

6. Copy the service URL shown at the top (e.g. `https://salesync-api.onrender.com`) and check it in a browser:
   - `https://salesync-api.onrender.com/api/health` should show `{"status":"ok"}`.
   - `https://salesync-api.onrender.com/docs` shows the API documentation.

---

## Step 5: Deploy the frontend (Netlify)

1. Sign up at https://www.netlify.com with your GitHub account.
2. Click **Add new site** → **Import an existing project** → **GitHub**, then select the **SaleSync** repository.
3. The build settings fill in automatically from `netlify.toml` (base `frontend`, command `npm run build`, publish `dist`). Leave them as they are.
4. Under **Environment variables**, click **Add environment variables** and add:

   | Key | Value |
   |---|---|
   | `VITE_API_URL` | Your Render URL from step 4, e.g. `https://salesync-api.onrender.com` (no trailing slash, no `/api`) |

5. Click **Deploy**. It takes 1–2 minutes.
6. *(Optional)* Give the site a nicer address: **Site configuration** → **Change site name** → `salesync` (if available) gives `https://salesync.netlify.app`.
7. Note your final Netlify URL.

> If the build fails with *"VITE_API_URL is not set"*, add the variable (**Site configuration** → **Environment variables**), then **Deploys** → **Trigger deploy**.

> Variables starting with `VITE_` are built into the website and are visible to anyone. Only put public values there, never passwords or keys.

---

## Step 6: Connect the frontend and backend

The backend only accepts browser requests from sites it trusts, so tell it your Netlify address.

1. In Render, open **salesync-api** → **Environment**.
2. Set:

   | Key | Value |
   |---|---|
   | `CORS_ORIGINS` | Your Netlify URL, e.g. `https://salesync.netlify.app` (no trailing slash). To allow several, separate them with commas. |
   | `FRONTEND_URL` | The same Netlify URL. It's used for the "View the order" links in emails. |

3. Click **Save, rebuild, and deploy** and wait until the deploy shows **Live**.

---

## Step 7: Check that it works

Open your Netlify URL:

1. Sign in as **sales@example.com / Sales@123**. The first sign-in may take up to a minute while Render wakes up.
2. Create an order for **2 × Business Laptop** (₹1,37,000). It should show **Pending approval**.
3. Sign in as **manager@example.com / Manager@123** and open **Approvals**. Approve the order.
4. Open **Email log** (as manager): both emails should show **Sent**. The demo users have `@example.com` addresses, which can't receive mail, so to see a real email arrive, sign in as **admin@example.com / Admin@123**, open **Users**, and create a manager or sales user with your own email address.
5. Refresh the page on a deep link such as `/orders/1`. It should load, not show a 404.

---

## Demo data vs. real use

With `SEED_DEMO_DATA=true` (the default in `render.yaml`), the first start creates demo users whose passwords are **published in this repository**, plus sample products and customers. That's fine for a demo or review. It's **not** safe for real business data.

For real use, **before the first deploy**:
- Set `SEED_DEMO_DATA` to `false`.
- Set `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` (8+ characters). Only this admin is created; it can then add the other users from the **Users** page.

Seeding only runs when the database has no users. If you already deployed with demo data, either deactivate the demo users from **Users** (as an admin you created), or start over with an empty database: in Aiven, open the `defaultdb` database and delete all its tables, then redeploy on Render.

---

## Automatic expiry

The deployment can switch itself off on a chosen date. This is set with `APP_EXPIRES_AT` in Render (**salesync-api** → **Environment**); `render.yaml` sets it to `2027-01-15T00:00:00+05:30`, midnight India time on 15 January 2027.

From that moment:
- The website shows **"This demo has ended"** instead of the sign-in page.
- Every API request answers `410 Gone` with code `app_expired`. Only `/api/health` (so Render keeps the service running normally) and `/api/v1/status` still respond.
- **Nothing is deleted.** All data stays in the database.

| To… | Do this in Render → Environment |
|---|---|
| Extend the demo | Change `APP_EXPIRES_AT` to a later date |
| Remove the expiry | Delete `APP_EXPIRES_AT` (or leave it empty) |
| End it now | Set it to the current date and time |

Saving the change redeploys the backend; the website follows automatically. Write dates as `YYYY-MM-DDTHH:MM:SS+05:30` for Indian time. A plain date such as `2027-01-15` means midnight UTC (5:30 AM in India).

The services themselves keep running after expiry. That costs nothing on the free plans. To shut them down completely, suspend the Render service and power off the Aiven database from their dashboards.

---

## Updating the live app

Push to `main`. Render and Netlify both rebuild and deploy automatically. Database migrations run on every backend start, so schema changes are applied for you.

```bash
git push origin main
```

---

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Sign-in says **"Cannot reach the server"** | Usually CORS. Check that `CORS_ORIGINS` in Render exactly matches the address in your browser bar: `https://`, no trailing slash, the same site name. Save and wait for the redeploy. Also check `VITE_API_URL` in Netlify, then **Trigger deploy**. |
| First request is very slow | The Render free service was asleep. Wait up to a minute; later requests are fast. |
| Render deploy fails: `Database not reachable` | Check the Aiven service is **Running**, that `DATABASE_URL` starts with `mysql+pymysql://`, the host and port are correct, special characters in the password are URL-encoded, and `DB_SSL` is `true`. |
| Render logs: `Access denied for user` | The user or password in `DATABASE_URL` is wrong. Copy it again from Aiven. |
| Emails show **FAILED** in Email log | Open the email in **Email log** to see the error. `Username and Password not accepted` means a wrong `SMTP_USER` or app password: create a new app password and check it has no spaces. A **timeout** or `Network is unreachable` means the host blocks outgoing email ports. Render's free plan may do this; orders and approvals still work, and email then needs an HTTPS email API or a paid Render plan. |
| Netlify build: `VITE_API_URL is not set` | Add it under **Site configuration** → **Environment variables**, then trigger a new deploy. |
| Changed `VITE_API_URL` but nothing changed | Netlify variables are built into the site; trigger a new deploy after changing them. |
| `/api/health` works but every page in the app logs you out | `JWT_SECRET` changed, which signs everyone out. Sign in again. |

To see what the backend is doing, check **Render → salesync-api → Logs**.

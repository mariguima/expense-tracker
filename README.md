# Expense Tracker

A React frontend, Flask API, and PostgreSQL database for tracking expenses. Docker Compose runs **only PostgreSQL** locally; Flask and React run on your computer in separate terminals.

You can run the application locally, but you can also check it out on our deployed app on Render: https://expense-tracker-6hip.onrender.com

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Docker Compose, running
- [Python](https://www.python.org/downloads/) 3.12 or newer
- [Node.js](https://nodejs.org/) 22 or newer, including npm

Run the following commands from the project root in PowerShell unless a step says otherwise. Check installations with `docker compose version`, `python --version`, and `node --version`.

## 1. Configure the local environment

Create local environment files from the committed examples:

```powershell
Copy-Item .env.example .env
Copy-Item backend/.env.example backend/.env
```

Edit both files. In the root `.env`, set `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`. In `backend/.env`, set `DATABASE_URL` using **the same values** and set a long, random `SECRET_KEY`. For example, if you keep the example database name and user and choose `my-local-password`, use:

```dotenv
# .env
POSTGRES_USER=expense_user
POSTGRES_PASSWORD=my-local-password
POSTGRES_DB=expense_tracker_db
```

```dotenv
# backend/.env
APP_ENV=development
DATABASE_URL=postgresql://expense_user:my-local-password@127.0.0.1:5432/expense_tracker_db
SECRET_KEY=replace-with-a-long-random-secret
FRONTEND_URL=http://localhost:5173
```

If your password contains URL punctuation such as `@`, `:`, `/`, or `#`, URL-encode it in `DATABASE_URL`. Keep both `.env` files private; Git ignores them. Generate a secret with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the output into `SECRET_KEY` in `backend/.env`. Keep the other example settings unless you need to change them.

## 2. Start PostgreSQL in Docker

From the project root:

```powershell
docker compose up -d db
docker compose ps
```

The database listens on `127.0.0.1:5432` and persists data in the Compose volume `pgdata`. Wait until `docker compose ps` shows the database as healthy before running migrations. If port 5432 is already in use, stop the other PostgreSQL server or change the Compose port mapping and the port in `DATABASE_URL` together.

## 3. Install and start Flask

In a **new terminal** at the project root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m flask --app run db upgrade
python run.py
```

The migration creates the database tables. Leave this terminal open. The API runs at `http://127.0.0.1:5000`; `http://127.0.0.1:5000/health` should return `{"status":"ok"}`. If PowerShell prevents virtual-environment activation, run `.\.venv\Scripts\python.exe` in place of `python` for the install, migration, and run commands.

On macOS or Linux, activate the environment with `source .venv/bin/activate` instead.

## 4. Install and start React

In **another terminal** at the project root:

```powershell
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173/signup](http://localhost:5173/signup). Vite forwards frontend `/api` requests to Flask on `127.0.0.1:5000`, so keep both terminals and Docker running. If signup or login shows a gateway error, check that Flask is still running and that `/health` responds.

## Password-reset email (optional locally)

Signup and login do not require email configuration. To send password-reset links through Gmail, enable 2-Step Verification on the **sending** Google account and create a [Google app password](https://myaccount.google.com/apppasswords). This is for sending mail; users still sign in to Expense Tracker with their email and password.

In the ignored `backend/.env`, set:

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-address@gmail.com
SMTP_PASSWORD=your-google-app-password
SMTP_USE_SSL=false
```

`SMTP_FROM` defaults to `SMTP_USERNAME`. Restart Flask after changing the file. From the `backend` directory, verify the connection without sending mail:

```powershell
python -B -m flask --app run check-email
```

Reset links expire after 30 minutes and work once. The current mail queue runs inside the Flask process, so production delivery retries need a durable queue. Render Free blocks outbound SMTP ports 25, 465, and 587; this Gmail setup is intended for local development or hosting that permits SMTP.

### Brevo email API for Render Free

Register and verify a sender in Brevo, then create an API key. Set these values in the ignored `backend/.env` locally, or in the Render web service's private environment settings when deployed:

```dotenv
BREVO_API_KEY=your-private-api-key
BREVO_SENDER_EMAIL=your-verified-sender@example.com
```

When both values are set, the backend sends reset and password-change emails through Brevo's HTTPS API instead of SMTP. Give a restricted Brevo API key **Transactional email: All** permission. `python -B -m flask --app run check-email` checks transactional-email read access without sending mail. Run `python -B -m flask --app run check-email --send-test` to send a harmless test message to the configured sender address; then check the inbox and Brevo's transactional logs. A successful read check does not prove sending works. If Brevo returns HTTP 403, check the key's permissions, Brevo's authorized-IP settings, and whether transactional sending is active. Never put a real API key in `.env.example` or Git. If a key was committed or shared, rotate it in Brevo.

See [SECURITY.md](SECURITY.md) for the remaining production security tasks.

## Useful commands

Run these from the project root unless otherwise noted:

```powershell
docker compose ps                 # Check database status
docker compose logs db            # Inspect database logs
docker compose stop db            # Stop the database; retain its data
docker compose up -d db           # Start it again
```

To inspect tables with PostgreSQL's command line inside Docker:

```powershell
docker compose exec db psql -U expense_user -d expense_tracker_db -c "\dt"
```

Replace the username and database name if you changed them in `.env`. To apply new migrations later, activate the backend environment and run `python -m flask --app run db upgrade` from `backend`.

**Data note:** `docker compose down` stops and removes containers but keeps the `pgdata` volume. `docker compose down -v` also deletes the volume and all local database data.

## Deploy to Render

The root [Dockerfile](Dockerfile) builds React, installs Flask, runs database migrations, and starts Waitress. The production WSGI entry point serves React at `/` and mounts the API at `/api`. This gives the browser and API one HTTPS origin, so the existing `/api` calls and secure login cookies work without cross-site configuration. Local development still uses Vite's proxy and Docker PostgreSQL.

1. Push this repository to GitHub. Never commit `.env` files or API keys.
2. In Render, choose **New → Blueprint**, connect the repository, and select the root `render.yaml`. Review the three resources it creates: one free web service, one free PostgreSQL database, and one free Key Value instance for rate limits. They are all placed in the Frankfurt region.
3. When Render prompts for `BREVO_API_KEY` and `BREVO_SENDER_EMAIL`, enter your private Brevo API key and the exact verified sender address. The key needs **Transactional email: All** permission. Render stores these values as environment variables, not in Git.
4. Deploy. The Blueprint generates separate app secrets and connects PostgreSQL and Key Value automatically. It also sets the site's HTTPS URL and hostname for password-reset links and allowed hosts. The web service runs `flask db upgrade` before starting the app. Its health check is `/api/health`.
5. Open the web service's `https://...onrender.com` URL. Test signup, login, expense creation, and a password reset for an account you own. If a page fails, inspect the web service's **Logs**; check Brevo's transactional logs for email delivery.

The free PostgreSQL instance expires after 30 days and has no backups. Use a paid or otherwise durable PostgreSQL database before storing real users' financial data. The free Key Value instance is in memory, so its rate-limit counters reset when it restarts. The current email queue is also in process and can lose pending messages during restarts. Render Free services sleep when idle, so the first request after inactivity can take longer.

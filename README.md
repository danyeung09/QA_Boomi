# QA Boomi

A QA/testing companion for teams running Dell Boomi AtomSphere integrations. It is
**not** a Boomi clone — it connects to a real Boomi account via the AtomSphere REST
API to monitor executions, and lets QA build Postman-style API test suites against
Boomi-published endpoints, run them on demand or on a schedule, and track pass/fail
history and trends.

## Features

- **Execution monitoring** — pulls `ExecutionRecord`s from Boomi AtomSphere and shows them on a dashboard.
- **API test suites** — define request/assertion-based test cases, run them manually or via cron schedules.
- **Test history & reporting** — every run is persisted with per-case results, a pass-rate trend chart, and CSV export.
- **Environments** — store one or more Boomi account connections; credentials are encrypted at rest (Fernet) and never redisplayed.

## Stack

- Backend: Python, FastAPI, SQLAlchemy (SQLite by default), APScheduler, httpx.
- Frontend: React + Vite, Tailwind CSS, Recharts.

## Documentation

- **[docs/SETUP.md](docs/SETUP.md)** — full installation, configuration, and troubleshooting guide.
- **[docs/USER_GUIDE.md](docs/USER_GUIDE.md)** — walkthrough of every page and feature, assertion/cron reference, common workflows.

The quick-start below is a condensed version of SETUP.md for convenience.

## Running it

### Backend

```bash
cd backend
python -m venv venv
./venv/Scripts/python -m pip install -r requirements.txt   # Windows
# source venv/bin/activate && pip install -r requirements.txt   # macOS/Linux
./venv/Scripts/python -m uvicorn app.main:app --reload
```

The API serves at `http://127.0.0.1:8000` (Swagger UI at `/docs`). A SQLite file
(`qa_boomi.db`) and an auto-generated credential-encryption key (`.fernet_key`) are
created on first run — set `FERNET_KEY` in `.env` (see `.env.example`) to pin it
explicitly for a real deployment instead of relying on the auto-generated file.

To try it immediately without a real Boomi account, seed demo data (with the
backend already running, since the seed script exercises the app's own mock endpoint):

```bash
./venv/Scripts/python seed_demo_data.py
```

This creates a demo Environment, a "Smoke Test Suite" with 3 test cases against the
built-in `/mock/echo` endpoint, and a 6-hourly schedule.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Serves at `http://localhost:5173` and talks to the backend at `http://127.0.0.1:8000`
(override with `VITE_API_BASE_URL`).

### Connecting to a real Boomi account

Go to **Environments**, add an environment with your AtomSphere **Account ID**,
**Username** (a Boomi login or an API-token username in the form
`BOOMI_TOKEN.<user>`), and **Token/Password**, then click **Test Connection**. Once
connected, build test suites against your Boomi-published API endpoints and use
**Executions → Sync Now** to pull recent `ExecutionRecord`s into the local
dashboard. See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for the full walkthrough.

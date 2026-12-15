# QA Boomi — Setup Guide

This guide walks through installing, configuring, and running QA Boomi from
scratch: the FastAPI backend, the React frontend, and (optionally) connecting
to a real Dell Boomi AtomSphere account.

## 1. Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.11+ | Backend runtime. Any recent CPython works. |
| Node.js 18+ | Frontend build/dev tooling (Vite). |
| A Dell Boomi AtomSphere account (optional) | Only needed for **real** execution sync / live API testing. The app is fully usable with seeded demo data without one. |

You do **not** need Docker, Postgres, or Redis to run this locally — the
backend defaults to a SQLite file and an in-process scheduler.

## 2. Backend setup

```bash
cd backend
python -m venv venv
```

Activate and install dependencies:

```bash
# Windows (Git Bash / PowerShell)
./venv/Scripts/python -m pip install -r requirements.txt

# macOS / Linux
source venv/bin/activate
pip install -r requirements.txt
```

### 2.1 Configuration

Copy `.env.example` to `.env` and adjust as needed:

```bash
cp .env.example .env
```

| Variable | Default | Purpose |
|---|---|---|
| `FERNET_KEY` | *(auto-generated)* | Symmetric key used to encrypt Boomi credentials at rest. If left blank, the app generates one on first run and stores it in `backend/.fernet_key`. **Set this explicitly for any deployment that isn't purely local/throwaway** — if `.fernet_key` is lost or regenerated, previously stored credentials become undecryptable and must be re-entered. |
| `DATABASE_URL` | `sqlite:///./qa_boomi.db` | SQLAlchemy connection string. Point this at Postgres/MySQL for anything beyond local use. |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated list of origins allowed to call the API. Add your deployed frontend's origin here in production. |
| `APP_PASSWORD` | *(blank)* | Shared password for the app, 12+ characters. While blank, the API only accepts connections from the machine it runs on. **Required to run on an internal server** — see section 3.2. |

### 2.2 Run the server

```bash
./venv/Scripts/python -m uvicorn app.main:app --reload
```

- API base URL: `http://127.0.0.1:8000`
- Interactive API docs (Swagger UI): `http://127.0.0.1:8000/docs`
- Health check: `GET /health` → `{"status": "ok"}`

On startup, the app creates all database tables automatically (no migration
step needed for SQLite) and starts the in-process scheduler, loading any
previously-configured schedules.

### 2.3 Seed demo data (recommended for first run)

With the backend already running (the seed script calls the app's own
`/mock/echo` endpoint over HTTP), run:

```bash
./venv/Scripts/python seed_demo_data.py
```

This creates:
- A demo **Environment** (no real Boomi credentials).
- A **"Smoke Test Suite"** with 3 test cases (two passing, one intentionally
  failing, to demonstrate assertion behavior).
- A **Schedule** running that suite every 6 hours.

The script is idempotent-ish: it skips seeding if any test suite already
exists, so it's safe to leave in place.

## 3. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

- Dev server: `http://localhost:5173`
- By default it talks to the backend at `http://127.0.0.1:8000`. Override
  with an environment variable if your backend runs elsewhere:

```bash
VITE_API_BASE_URL=http://127.0.0.1:9000 npm run dev
```

Open `http://localhost:5173` in a browser — you should land on the
**Dashboard**.

### 3.1 Production build

```bash
npm run build   # outputs static assets to frontend/dist
npm run preview # serve the production build locally to sanity-check it
```

Serve `frontend/dist` with any static file host (nginx, S3+CloudFront,
etc.), and set `CORS_ORIGINS` on the backend to that host's origin.

### 3.2 Running on an internal server

1. In `backend/.env`, set `APP_PASSWORD` to a long random password, set
   `CORS_ORIGINS` to the address people will open (e.g.
   `http://qa-server:8080`), and set `FERNET_KEY` explicitly.
2. Start the backend so other machines can reach it (no `--reload`):

   ```bash
   ./venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

3. Build the frontend with the server's address, since it runs in each user's
   own browser, then serve `frontend/dist` from any static file host:

   ```bash
   VITE_API_BASE_URL=http://qa-server:8000 npm run build
   ```

   The host must serve `index.html` for unknown paths, or reloading a page such
   as `/test-runs/5` gives a 404.
4. Put HTTPS in front of both (e.g. nginx or IIS) if you can. Over plain HTTP the
   password and any credentials you enter can be read on the network.

Always set `APP_PASSWORD` when using a reverse proxy: proxied requests can look
like they come from the server itself. The password is shared, so everyone who
has it has full access and there is no record of who did what. Change it, and
restart the backend, when someone leaves.

## 4. Connecting a real Boomi AtomSphere account

1. In the app, go to **Environments → Add Environment**.
2. Fill in:
   - **Name** — a label, e.g. "Production" or "QA Sandbox".
   - **Account ID** — your Boomi AtomSphere account ID.
   - **Username** — either your Boomi login email, or an API-token username
     in the form `BOOMI_TOKEN.<user>` if you're using token-based auth.
   - **Token / Password** — the matching password or API token.
   - **Base URL** — leave as `https://api.boomi.com/api/rest/v1` unless
     Boomi has given you a different regional endpoint.
3. Click **Test Connection**. A successful response confirms the credentials
   and account ID are valid and reachable.
4. Go to **Executions**, select the environment, and click **Sync Now** to
   pull recent `ExecutionRecord`s into the local dashboard.
5. Create a **Test Suite** with `environment_id` pointed at this environment,
   and add test cases whose URLs are your Boomi-published API endpoints.

Credentials are encrypted with the `FERNET_KEY` before being stored and are
never returned by the API after saving — the UI will not display a
previously-saved token.

## 5. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Frontend shows network errors on every page | Backend isn't running, or `VITE_API_BASE_URL` / `CORS_ORIGINS` mismatch the actual host/port. |
| "Authentication failed" on Test Connection | Wrong username/token format — try the `BOOMI_TOKEN.<user>` form if using an API token rather than a login. |
| Schedule's "Next Run" stays blank | The cron expression is invalid, or the schedule was created directly in the database rather than via the API/UI (bypasses scheduler registration) — restart the backend to re-register all enabled schedules from the database. |
| Credentials suddenly stop decrypting | `backend/.fernet_key` was deleted/regenerated. Re-enter credentials for affected environments; going forward, set `FERNET_KEY` explicitly in `.env` to avoid this. |
| "This server only accepts local connections" | You are connecting from another machine, or through a hostname, and `APP_PASSWORD` is not set. Set it in `backend/.env` and restart. |
| Port 5173 or 8000 already in use | Another process (often a previous dev server) is still bound. Stop it, or run Vite/uvicorn on a different port and update `VITE_API_BASE_URL` / `CORS_ORIGINS` accordingly. |

# NetPulse

NetPulse is one FastAPI, SQLite, and React application for hands-ons 1–7 and 9. It stores network inventory and offline alerts, traces API requests, and shows device and alert analytics. Admins manage inventory and Viewers have read-only access.

## Run locally

Use Python 3.11 or newer and Node.js 20.19 or later in the 20.x series, or 22.12 and newer. Run the backend commands from this directory.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

On Windows, activate the environment with `.\.venv\Scripts\Activate.ps1` and copy `.env.example` to `.env` only if it is missing. Set distinct local values for `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` in `.env`. Each must contain 12–256 characters. `JWT_SECRET_KEY` is optional for a single local process. When left blank, NetPulse generates a new signing key on each server start. To keep tokens valid across restarts, generate a key locally using the command in `.env.example` and save it in `.env`.

If you already have a database, stop NetPulse and back it up before the first start of this version. For the default path on macOS or Linux, run `sqlite3 netpulse.db ".backup netpulse-before-hands-on-9.sqlite3"`. The first start adds the `users` table using SQLAlchemy and keeps the existing devices and alerts. The default database is `netpulse.db` in the project root. Set `NETPULSE_DB_PATH` to an isolated SQLite file for optional lab walkthroughs.

```bash
python -m scripts.seed_users
python -m uvicorn app.main:app --reload --port 8001 --no-access-log
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the dashboard at [127.0.0.1:5173](http://127.0.0.1:5173) and sign in as `admin` or `viewer` with the corresponding local password. Swagger is at [127.0.0.1:8001/docs](http://127.0.0.1:8001/docs). The Vite proxy forwards `/api` requests to FastAPI. Set `NETPULSE_API_TARGET` for a different backend URL. For direct cross-origin calls, `CORS_ORIGINS` defaults to the `localhost` and `127.0.0.1` Vite origins on port 5173.

## Load demo data

These scripts can run repeatedly. Existing device rows and credentials are preserved.

```bash
python -m scripts.seed_devices
python -m scripts.seed_alerts
python -m scripts.seed_users
```

The device script loads the 15 specified inventory rows and skips matching demo IDs, names, or IP addresses. The alert script backs up SQLite before changes and adds four marked alerts, including two for the same device. To remove those four demo markers, run `python -m scripts.seed_alerts --cleanup`. This command also creates a backup. An offline device can have zero alerts if it was first registered as offline.

## API and permissions

FastAPI generates `/openapi.json` from the route declarations and Pydantic models. Swagger UI at `/docs` reads that schema to display the available operations, parameters, and documented responses.

| Operation | Public | Viewer | Admin |
| --- | --- | --- | --- |
| `GET /health`, `GET /docs`, `GET /openapi.json`, `POST /auth/login` | Yes | Yes | Yes |
| `GET /auth/me` | | Yes | Yes |
| `GET /devices`, `GET /devices/summary`, `GET /devices/{device_id}` | | Yes | Yes |
| `GET /devices/{device_id}/probe`, `GET /alerts`, `GET /analytics/devices` | | Yes | Yes |
| `POST /devices`, `PATCH /devices/{device_id}/status` | | | Yes |

In Swagger, use `POST /auth/login` and paste the returned access token into **Authorize**. The request header for protected calls is `Authorization: Bearer <access_token>`. Invalid or missing credentials return 401 and a Viewer attempting a write receives 403. Duplicate IDs return 409, unknown devices return 404, and invalid registration or query inputs return 422.

A registration takes a device ID, name, type, IPv4 address, and optional status. Device types are `router`, `switch`, and `server`. Status defaults to `online`.

```json
{
  "device_id": "RTR-106",
  "name": "Chennai-Edge-Router",
  "device_type": "router",
  "ip_address": "192.168.80.10",
  "status": "online"
}
```

`GET /devices` returns a JSON array ordered by device ID. Apply `status`, `device_type`, and case-insensitive `search` over ID, name, or IP, individually or together. For example, `/devices?status=online&device_type=router&search=Cisco`. Omitting both pagination parameters returns all matches. `limit` accepts 1–100, `offset` starts at 0, and offset alone uses a 25-record page. Search text accepts up to 256 characters. The dashboard summary and analytics use the full inventory.

After registering an online device, send `PATCH /devices/RTR-106/status` with `{"status":"offline"}`. The status and alert are committed together. Repeat the patch and check `GET /alerts` to verify a single alert. The probe awaits a simulated result without contacting a device or changing inventory.

## Request tracing

Every HTTP response carries `X-Request-ID`. Clients can send 1–64 letters, digits, underscores, or hyphens. NetPulse generates a UUID for absent or invalid IDs. A request ID groups one API operation across the route and service. The device ID identifies the stored device.

Set `X-Request-ID: lab-trace-401` when making a status update. The application emits JSON events for the status change, offline alert, and request completion with the same ID. Completion logs include the HTTP method, route path, status code, and duration in milliseconds. INFO records application activity, WARNING records handled domain errors, and ERROR records unexpected failures with sanitized stack frame locations.

Logging omits bodies, credentials, and query strings. The processor masks exact top-level sensitive keys such as `password`, `token`, `api_key`, `authorization`, and `secret`, regardless of case. Keep sensitive and nested payloads out of logging calls. Start Uvicorn with `--no-access-log` when you want the structured request log to be the sole access record.

## What each milestone contributes

| Hands-on | Where to find it |
| --- | --- |
| 1 | FastAPI routes, device schemas, service, repository interface, and the online-to-offline alert rule. |
| 2 | Domain models and exceptions, Python summary collections, and the simulated async probe and timing example. |
| 3 | SQLAlchemy devices and alerts with SQLite persistence and an isolated CRUD example. |
| 4 | Structured JSON logs, safe errors, request IDs, and trace tests. |
| 5 | List filters and pagination, 15 demo devices, and the React inventory and summary cards. |
| 6 | Add Device form, backend search and combined filters, and clear/loading/error states. |
| 7 | SQLite analytics with grouped counts, alert joins, repeated alerts, latest alerts, and a repeatable demo seed. |
| 9 | Argon2 hashing, expiring JWTs, role checks, demo users, and the protected dashboard. |

The routes handle HTTP validation and response codes, the service owns business rules, and the repository handles SQL. When a device moves from online to offline, the service creates an alert and asks the repository to save it. Hands-ons 1 and 2 kept devices and alerts in process memory, so restarting Uvicorn cleared them. Starting in Hands-on 3, the application uses a SQLite implementation of the `DeviceRepository` protocol and keeps records across restarts. The dependency commits successful transactions, rolls back failures, and closes the session. Conditional writes keep duplicate registrations and simultaneous offline requests consistent.

Uvicorn runs FastAPI as an ASGI application. ASGI supports async I/O such as the simulated probe. The probe moves the synchronous SQLAlchemy lookup to a worker thread to avoid blocking the event loop. WSGI uses a synchronous request/response interface.

`GET /analytics/devices` reads one SQLite snapshot. Type and status counts use `COUNT` and `GROUP BY`. A left join retains devices with zero alerts, an inner join plus `HAVING` locates devices with multiple alerts, and an ordered subquery provides the five newest alerts. `EXPLAIN QUERY PLAN` used the existing alert device-ID index for grouped joins and a temporary sort for the latest-alert query. No additional index was needed for the demo dataset.

## Verify the project

```bash
python -m pytest -q
python -m examples.async_probe_demo
python -m examples.sqlite_crud_demo
git diff --check
cd frontend
npm run build
```

Tests use temporary SQLite databases. The async example compares three sequential probes with three concurrent probes. The CRUD example demonstrates deletion in its own temporary SQLite file. The live application has no public delete route.

For the dashboard walkthrough, sign in as the Admin, add a fresh device and change its status. Check that search, status and type filters work together, and that Clear Filters restores the inventory. Sign out and sign in as the Viewer to verify the read-only dashboard. Refresh to verify that in-memory authentication requires a fresh login. See [Security assessment](SECURITY_ASSESSMENT.md) for the controls and deployment limits.

The [submission evidence](evidence/README.md) maps screenshots and verification results to each hands-on.

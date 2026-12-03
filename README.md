# NetPulse

NetPulse is a small FastAPI service for registering network devices, tracking their status, and recording alerts when a device moves from online to offline. This project keeps data in memory and demonstrates typed repository contracts, collection summaries, domain exceptions, and simulated asynchronous I/O.

## Requirements

- Python 3.11 or newer
- Dependencies from `requirements.txt`

## Set up and run

From the project root, create and activate a virtual environment, install dependencies, then start the API:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the Swagger interface. The API provides:

- `POST /devices` to register a device
- `GET /devices` to list devices
- `GET /devices/summary` to count devices and list unique device types
- `GET /devices/{device_id}` to retrieve a device
- `PATCH /devices/{device_id}/status` to update a device status
- `GET /devices/{device_id}/probe` to return a simulated probe result
- `GET /alerts` to list status-change alerts
- `GET /health` for a health check

Register a device with a JSON body such as:

```json
{
  "device_id": "RTR-101",
  "name": "Branch Router",
  "device_type": "router",
  "ip_address": "192.168.10.1",
  "status": "online"
}
```

For the walkthrough in Swagger, register `RTR-101` as a router at `192.168.10.1` and `SW-102` as a switch at `192.168.10.2`, both online. The summary should report two devices, two online, zero offline, and `device_types` of `["router", "switch"]`. Patch `RTR-101` to offline; the summary should then report one offline device and `GET /alerts` should contain one alert. Repeating the same patch should leave the alert count at one. Probing `RTR-101` returns a simulated result and leaves its status unchanged.

The service returns HTTP 409 when a device ID is already registered, HTTP 404 when a requested device is missing, and HTTP 422 for invalid request data. An alert is added only when a device changes from `online` to `offline`; repeating the same offline update does not create another alert. The probe waits briefly and returns a simulated result without contacting a real device or changing status.

## Tests and async demo

When ready to run them, use:

```bash
python -m pytest -q
python -m examples.async_probe_demo
```

The demo compares three sequential simulated waits with three concurrent waits. Both use the same probe function as the API.

## In-memory data

Devices and alerts are held in a shared in-memory repository. They reset whenever the application process restarts. This project intentionally has no database or persistence layer.

## Capstone submission evidence

- [Swagger endpoint screenshot](submission-evidence/swagger-endpoints.png) showing the summary and probe routes
- Swagger responses for the [two devices](submission-evidence/swagger-devices.json), [device summary](submission-evidence/swagger-summary.json), [single offline alert](submission-evidence/swagger-alerts.json), and [simulated probe](submission-evidence/swagger-probe.json)
- Terminal output from [pytest](submission-evidence/pytest.txt) and the [async demo](submission-evidence/async-demo.txt)
- [Live API walkthrough](submission-evidence/api-workflow.txt) covering error responses, the repeated offline update, and the reset after restarting Uvicorn

# NetPulse

NetPulse is a FastAPI lab for registering routers, switches, and servers, updating their reported status, and recording offline alerts. All devices and alerts live in memory and are cleared when the application process restarts.

## Start locally after review

Open the `NetPulse` folder in your editor. Use Python 3.10 or newer. From the project root, create and activate a virtual environment, then select it as the Python interpreter.

```sh
python -m venv .venv
```

- macOS or Linux uses `source .venv/bin/activate`.
- Windows PowerShell uses `.\.venv\Scripts\Activate.ps1`.

```sh
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Swagger walkthrough

Start with a fresh server process for an empty device and alert list. Open [Swagger UI](http://127.0.0.1:8000/docs). Check the six operations and confirm that `GET /health` returns HTTP 200 with `{"status":"ok"}`.

| Method | Path | Success | Documented domain error |
| --- | --- | --- | --- |
| POST | `/devices` | 201 | 409 for a duplicate ID |
| GET | `/devices` | 200 | |
| GET | `/devices/{device_id}` | 200 | 404 for an unknown ID |
| PATCH | `/devices/{device_id}/status` | 200 | 404 for an unknown ID |
| GET | `/alerts` | 200 | |
| GET | `/health` | 200 | |

1. In `POST /devices`, select **Try it out**, paste this JSON, and select **Execute**. Expect HTTP 201.

   ```json
   {
     "device_id": "RTR-101",
     "name": "Branch Router",
     "device_type": "router",
     "ip_address": "192.168.10.1",
     "status": "online"
   }
   ```

2. In `PATCH /devices/{device_id}/status`, enter `RTR-101` as the path parameter and execute this request. Expect HTTP 200 and an `offline` status in the response.

   ```json
   { "status": "offline" }
   ```

3. Run `GET /alerts`. Expect one alert for `RTR-101` with a UTC timestamp. Repeat the same PATCH, then run `GET /alerts` again. Expect the same single alert.
4. Repeat the registration request to check HTTP 409. Get or update an unknown device ID to check HTTP 404. Use an invalid IPv4 address, device type, or status in a request to check HTTP 422.
5. Restart the server and check that `GET /devices` and `GET /alerts` both return empty lists.

FastAPI generates the [OpenAPI document](http://127.0.0.1:8000/openapi.json) from the route decorators, request and response models, and documented responses. Swagger UI reads that document to show operations, validation rules, and request examples.

## Tests

Run from the project root after installing the dependencies. Every test uses its own repository.

```sh
python -m pytest -q
```

## Architecture

- **Routes** accept HTTP requests, use Pydantic models for validation and responses, and translate service errors into HTTP responses.
- **Service** enforces unique device IDs, handles unknown IDs, and detects online-to-offline transitions.
- **Repository** stores devices and alerts in instance-level collections and returns copies so callers can safely use them.
- **Events** build offline alerts with a UTC timestamp and save them through the repository.

NetPulse is a modular monolith because one FastAPI application deploys these modules together. To use a database later, supply a repository with the same methods and behavior when wiring up the service in `app/main.py`. The device rules and alert criteria stay in the service.

## Submission evidence

- [ ] Screenshot of the six Swagger operations.
- [ ] Screenshot of the HTTP 201 registration response.
- [ ] Screenshot of one alert in `GET /alerts` after two offline updates.
- [ ] Screenshot of the passing pytest summary.
- [ ] Short explanation of the four layers and how database storage could be added later.

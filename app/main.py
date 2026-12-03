from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError
from app.models.device import Device
from app.models.schemas import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatusUpdate,
    DeviceSummaryResponse,
)
from app.repositories.memory import InMemoryDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


repository = InMemoryDeviceRepository()
device_service = DeviceService(repository)
app = FastAPI(title="NetPulse API", version="2.0.0")


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(_, exc: DeviceAlreadyExistsError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(_, exc: DeviceNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.post("/devices", response_model=DeviceResponse, status_code=201)
def register_device(payload: DeviceCreate) -> Device:
    device = Device(**payload.model_dump())
    return device_service.register_device(device)


@app.get("/devices", response_model=list[DeviceResponse])
def list_devices() -> list[Device]:
    return device_service.list_devices()


# Keep this static route before /devices/{device_id} so "summary" is not
# interpreted as a device ID.
@app.get("/devices/summary", response_model=DeviceSummaryResponse)
def get_device_summary() -> dict[str, int | list[str]]:
    return device_service.get_device_summary()


@app.get("/devices/{device_id}", response_model=DeviceResponse)
def get_device(device_id: str) -> Device:
    return device_service.get_device(device_id)


@app.patch("/devices/{device_id}/status", response_model=DeviceResponse)
def update_device_status(device_id: str, payload: DeviceStatusUpdate) -> Device:
    return device_service.update_status(device_id, payload.status)


@app.get("/devices/{device_id}/probe")
async def probe_device(device_id: str) -> dict[str, str | bool]:
    device_service.get_device(device_id)
    return await simulate_device_probe(device_id)


@app.get("/alerts", response_model=list[AlertResponse])
def list_alerts():
    return device_service.list_alerts()


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}

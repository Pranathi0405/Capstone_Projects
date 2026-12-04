from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import structlog
from fastapi import Depends, FastAPI, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.middleware.errors import ServerErrorMiddleware

from app.auth import get_current_user, require_admin
from app.config import CORS_ORIGINS
from app.db.database import Base, engine, get_session
from app.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError
from app.logging_config import configure_logging, safe_device_id
from app.middleware import RequestTracingMiddleware
from app.models.analytics import DeviceAnalyticsResponse
from app.models.device import Alert, Device, DeviceStatus
from app.models.schemas import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatusUpdate,
    DeviceSummaryResponse,
    ErrorResponse,
)
from app.repositories.analytics import get_device_analytics
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.routes.auth import router as auth_router
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


log = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="NetPulse API", version="9.0.0", lifespan=lifespan)


async def unexpected_error_response(_request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Render unexpected error responses inside CORS and tracing so they get the
# same response headers as other outcomes before the server sees the failure.
app.add_middleware(ServerErrorMiddleware, handler=unexpected_error_response)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestTracingMiddleware)
app.include_router(auth_router)

read_dependencies = [Depends(get_current_user)]
write_dependencies = [Depends(require_admin)]
read_responses = {401: {"model": ErrorResponse, "description": "Invalid credentials"}}
write_responses = {
    **read_responses,
    403: {"model": ErrorResponse, "description": "Administrator permissions required"},
}
missing_device = {"model": ErrorResponse, "description": "Device was not found"}


def get_device_service(
    session: Session = Depends(get_session, scope="function"),
) -> DeviceService:
    return DeviceService(SQLAlchemyDeviceRepository(session))


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    _request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    log.warning(
        "device_registration_conflict",
        error_type=type(exc).__name__,
        device_id=safe_device_id(exc.device_id),
    )
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(_request: Request, exc: DeviceNotFoundError) -> JSONResponse:
    log.warning(
        "device_not_found", error_type=type(exc).__name__, device_id=safe_device_id(exc.device_id)
    )
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    details = [
        {key: error[key] for key in ("type", "loc", "msg")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=201,
    dependencies=write_dependencies,
    responses={
        **write_responses,
        409: {"model": ErrorResponse, "description": "Device ID already exists"},
    },
)
def register_device(
    payload: DeviceCreate,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> Device:
    log.info("device_registration_requested", device_id=safe_device_id(payload.device_id))
    return service.register_device(Device(**payload.model_dump()))


@app.get(
    "/devices", response_model=list[DeviceResponse],
    dependencies=read_dependencies, responses=read_responses,
)
def list_devices(
    service: DeviceService = Depends(get_device_service, scope="function"),
    status: DeviceStatus | None = None,
    device_type: str | None = None,
    search: Annotated[str | None, Query(max_length=256)] = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    offset: Annotated[int | None, Query(ge=0, le=2**63 - 1)] = None,
) -> list[Device]:
    return service.list_devices(
        status=status, device_type=device_type, search=search, limit=limit, offset=offset
    )


@app.get(
    "/devices/summary", response_model=DeviceSummaryResponse,
    dependencies=read_dependencies, responses=read_responses,
)
def get_device_summary(
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> dict[str, int | list[str]]:
    return service.get_device_summary()


@app.get(
    "/devices/{device_id}", response_model=DeviceResponse,
    dependencies=read_dependencies, responses={**read_responses, 404: missing_device},
)
def get_device(
    device_id: str,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> Device:
    return service.get_device(device_id)


@app.patch(
    "/devices/{device_id}/status", response_model=DeviceResponse,
    dependencies=write_dependencies, responses={**write_responses, 404: missing_device},
)
def update_device_status(
    device_id: str,
    payload: DeviceStatusUpdate,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> Device:
    return service.update_status(device_id, payload.status)


@app.get(
    "/devices/{device_id}/probe", dependencies=read_dependencies,
    responses={**read_responses, 404: missing_device},
)
async def probe_device(
    device_id: str,
    service: DeviceService = Depends(get_device_service, scope="function"),
) -> dict[str, str | bool]:
    # SQLAlchemy is synchronous; move the lookup off the async event loop.
    await run_in_threadpool(service.get_device, device_id)
    return await simulate_device_probe(device_id)


@app.get(
    "/alerts", response_model=list[AlertResponse],
    dependencies=read_dependencies, responses=read_responses,
)
def list_alerts(service: DeviceService = Depends(get_device_service, scope="function")) -> list[Alert]:
    return service.list_alerts()


@app.get(
    "/analytics/devices", response_model=DeviceAnalyticsResponse,
    dependencies=read_dependencies, responses=read_responses,
)
def device_analytics(
    session: Session = Depends(get_session, scope="function"),
) -> DeviceAnalyticsResponse:
    return get_device_analytics(session)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}

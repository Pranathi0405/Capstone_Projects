from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    ErrorResponse,
    HealthResponse,
    StatusUpdate,
)
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


router = APIRouter()


async def get_device_service(request: Request) -> DeviceService:
    return request.app.state.device_service


DeviceServiceDependency = Annotated[DeviceService, Depends(get_device_service)]


@router.post(
    "/devices",
    response_model=DeviceResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_409_CONFLICT: {
            "model": ErrorResponse,
            "description": "The device ID is already registered.",
        }
    },
    tags=["devices"],
)
async def register_device(
    device: DeviceCreate, service: DeviceServiceDependency
) -> DeviceResponse:
    try:
        return service.register(device)
    except DeviceAlreadyExistsError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(error)
        ) from error


@router.get("/devices", response_model=list[DeviceResponse], tags=["devices"])
async def list_devices(service: DeviceServiceDependency) -> list[DeviceResponse]:
    return service.list()


@router.get(
    "/devices/{device_id}",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "The device ID was not found.",
        }
    },
    tags=["devices"],
)
async def get_device(device_id: str, service: DeviceServiceDependency) -> DeviceResponse:
    try:
        return service.get(device_id)
    except DeviceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error


@router.patch(
    "/devices/{device_id}/status",
    response_model=DeviceResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {
            "model": ErrorResponse,
            "description": "The device ID was not found.",
        }
    },
    tags=["devices"],
)
async def update_device_status(
    device_id: str, update: StatusUpdate, service: DeviceServiceDependency
) -> DeviceResponse:
    try:
        return service.update_status(device_id, update.status)
    except DeviceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(error)
        ) from error


@router.get("/alerts", response_model=list[AlertResponse], tags=["alerts"])
async def list_alerts(service: DeviceServiceDependency) -> list[AlertResponse]:
    return service.list_alerts()


@router.get("/health", response_model=HealthResponse, tags=["health"])
async def get_health() -> HealthResponse:
    return HealthResponse(status="ok")

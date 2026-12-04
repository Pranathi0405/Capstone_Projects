from datetime import datetime
from ipaddress import IPv4Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.models.device import DeviceStatus


class DeviceCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{
        "device_id": "RTR-101",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.1",
        "status": "online",
    }]})

    device_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$", max_length=64)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    device_type: Literal["router", "switch", "server"]
    ip_address: str = Field(json_schema_extra={"format": "ipv4"})
    status: DeviceStatus = DeviceStatus.ONLINE

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        try:
            return str(IPv4Address(value))
        except ValueError:
            raise ValueError("Expected a valid IPv4 address") from None


class DeviceStatusUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "offline"}]})

    status: DeviceStatus


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: str
    name: str
    device_type: str
    ip_address: str
    status: DeviceStatus


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    device_id: str
    message: str
    created_at: datetime


class DeviceSummaryResponse(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    device_types: list[str]


class ErrorResponse(BaseModel):
    detail: str

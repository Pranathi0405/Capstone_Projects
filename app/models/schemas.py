from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.device import DeviceStatus


class DeviceCreate(BaseModel):
    device_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    device_type: str = Field(min_length=1)
    ip_address: str = Field(min_length=1)
    status: DeviceStatus = DeviceStatus.ONLINE


class DeviceStatusUpdate(BaseModel):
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

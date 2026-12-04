from datetime import datetime

from pydantic import BaseModel


class DeviceTypeCounts(BaseModel):
    device_type: str
    total_devices: int = 0
    online_count: int = 0
    offline_count: int = 0


class DeviceStatusCount(BaseModel):
    status: str
    device_count: int


class DeviceAlertCount(BaseModel):
    device_id: str
    device_name: str
    alert_count: int


class LatestAlert(BaseModel):
    id: int
    device_id: str
    device_name: str
    message: str
    created_at: datetime


class DeviceAnalyticsResponse(BaseModel):
    total_devices: int
    online_count: int
    offline_count: int
    counts_by_type: list[DeviceTypeCounts]
    counts_by_status: list[DeviceStatusCount]
    total_alerts: int
    alert_counts_by_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestAlert]

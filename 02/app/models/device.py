from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class DeviceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"


@dataclass
class Device:
    device_id: str
    name: str
    device_type: str
    ip_address: str
    status: DeviceStatus


@dataclass
class Alert:
    device_id: str
    message: str
    created_at: datetime

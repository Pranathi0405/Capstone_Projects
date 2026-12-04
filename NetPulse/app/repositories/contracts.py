from typing import Protocol

from app.models.device import Alert, Device, DeviceStatus

DEFAULT_PAGE_SIZE = 25


class DeviceRepository(Protocol):
    def add_device(self, device: Device) -> Device:
        """Insert a device or raise DeviceAlreadyExistsError."""
        ...

    def get_device(self, device_id: str) -> Device | None: ...

    def list_devices(
        self,
        *,
        status: DeviceStatus | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Device]: ...

    def update_device_status(
        self, device_id: str, status: DeviceStatus
    ) -> tuple[Device, DeviceStatus] | None:
        """Return the updated device and previous status, or None if missing."""
        ...

    def add_alert(self, alert: Alert) -> Alert: ...

    def list_alerts(self) -> list[Alert]: ...

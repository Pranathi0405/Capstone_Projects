from datetime import datetime, timezone

from app.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError
from app.models.device import Alert, Device, DeviceStatus
from app.repositories.contracts import DeviceRepository


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository

    def register_device(self, device: Device) -> Device:
        if self.repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        return self.repository.add_device(device)

    def list_devices(self) -> list[Device]:
        return self.repository.list_devices()

    def get_device(self, device_id: str) -> Device:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> Device:
        device = self.get_device(device_id)
        previous_status = device.status
        updated = self.repository.update_device_status(device_id, status)
        if updated is None:
            # Keep the domain error consistent if a repository implementation
            # reports the device missing during the update.
            raise DeviceNotFoundError(device_id)
        if previous_status == DeviceStatus.ONLINE and status == DeviceStatus.OFFLINE:
            self.repository.add_alert(
                Alert(
                    device_id=device_id,
                    message=f"Device '{device_id}' went offline",
                    created_at=datetime.now(timezone.utc),
                )
            )
        return updated

    def list_alerts(self) -> list[Alert]:
        return self.repository.list_alerts()

    def get_device_summary(self) -> dict[str, int | list[str]]:
        devices = self.repository.list_devices()
        statuses = [device.status for device in devices]
        device_types = {device.device_type for device in devices}
        return {
            "total_devices": len(devices),
            "online_count": statuses.count(DeviceStatus.ONLINE),
            "offline_count": statuses.count(DeviceStatus.OFFLINE),
            "device_types": sorted(device_types),
        }

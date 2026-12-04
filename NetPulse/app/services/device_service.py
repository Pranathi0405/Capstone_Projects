from datetime import datetime, timezone

import structlog

from app.exceptions import DeviceNotFoundError
from app.logging_config import safe_device_id
from app.models.device import Alert, Device, DeviceStatus
from app.repositories.contracts import DeviceRepository

log = structlog.get_logger(__name__)


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self.repository = repository

    def register_device(self, device: Device) -> Device:
        registered = self.repository.add_device(device)
        log.info("device_registered", device_id=safe_device_id(registered.device_id))
        return registered

    def list_devices(
        self,
        *,
        status: DeviceStatus | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Device]:
        return self.repository.list_devices(
            status=status,
            device_type=device_type,
            search=search,
            limit=limit,
            offset=offset,
        )

    def get_device(self, device_id: str) -> Device:
        device = self.repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(self, device_id: str, status: DeviceStatus) -> Device:
        transition = self.repository.update_device_status(device_id, status)
        if transition is None:
            raise DeviceNotFoundError(device_id)
        updated, previous_status = transition
        if previous_status != updated.status:
            log.info(
                "device_status_changed",
                device_id=safe_device_id(device_id),
                previous_status=previous_status.value,
                status=updated.status.value,
            )
        if previous_status == DeviceStatus.ONLINE and updated.status == DeviceStatus.OFFLINE:
            self.repository.add_alert(
                Alert(
                    device_id=device_id,
                    message=f"Device '{device_id}' went offline",
                    created_at=datetime.now(timezone.utc),
                )
            )
            log.info("offline_alert_created", device_id=safe_device_id(device_id))
        return updated

    def list_alerts(self) -> list[Alert]:
        return self.repository.list_alerts()

    def get_device_summary(self) -> dict[str, int | list[str]]:
        devices = self.repository.list_devices()
        statuses = [device.status for device in devices]
        return {
            "total_devices": len(devices),
            "online_count": statuses.count(DeviceStatus.ONLINE),
            "offline_count": statuses.count(DeviceStatus.OFFLINE),
            "device_types": sorted({device.device_type for device in devices}),
        }

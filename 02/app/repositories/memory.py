from app.models.device import Alert, Device, DeviceStatus


class InMemoryDeviceRepository:
    """Store devices and alerts in process memory."""

    def __init__(self) -> None:
        self._devices: dict[str, Device] = {}
        self._alerts: list[Alert] = []

    def add_device(self, device: Device) -> Device:
        self._devices[device.device_id] = device
        return device

    def get_device(self, device_id: str) -> Device | None:
        return self._devices.get(device_id)

    def list_devices(self) -> list[Device]:
        return list(self._devices.values())

    def update_device_status(
        self, device_id: str, status: DeviceStatus
    ) -> Device | None:
        device = self._devices.get(device_id)
        if device is None:
            return None
        device.status = status
        return device

    def add_alert(self, alert: Alert) -> Alert:
        self._alerts.append(alert)
        return alert

    def list_alerts(self) -> list[Alert]:
        return list(self._alerts)

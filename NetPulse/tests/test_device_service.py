from datetime import timedelta

import pytest

from app.models import DeviceCreate, DeviceResponse
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def repository() -> InMemoryDeviceRepository:
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository: InMemoryDeviceRepository) -> DeviceService:
    return DeviceService(repository)


@pytest.fixture
def device() -> DeviceCreate:
    return DeviceCreate(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
    )


def test_registers_device_with_default_online_status(
    service: DeviceService, device: DeviceCreate
) -> None:
    registered = service.register(device)

    assert registered == DeviceResponse(
        device_id="RTR-101",
        name="Branch Router",
        device_type="router",
        ip_address="192.168.10.1",
        status="online",
    )
    assert service.get(device.device_id) == registered
    assert service.list() == [registered]


def test_rejects_duplicate_device_id(
    service: DeviceService, device: DeviceCreate
) -> None:
    registered = service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)

    assert service.list() == [registered]


def test_getting_or_updating_a_missing_device_raises(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get("missing")

    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing", "offline")


def test_registering_an_offline_device_creates_no_alert(
    service: DeviceService, repository: InMemoryDeviceRepository
) -> None:
    registered = service.register(
        DeviceCreate(
            device_id="SRV-101",
            name="Branch Server",
            device_type="server",
            ip_address="192.168.10.2",
            status="offline",
        )
    )

    assert registered.status == "offline"
    assert repository.list_alerts() == []


def test_online_to_offline_transition_creates_one_utc_alert(
    service: DeviceService, repository: InMemoryDeviceRepository, device: DeviceCreate
) -> None:
    service.register(device)

    updated = service.update_status(device.device_id, "offline")

    assert updated.status == "offline"
    assert service.get(device.device_id) == updated
    alerts = repository.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].message == "Device RTR-101 went offline."
    assert alerts[0].timestamp.utcoffset() == timedelta(0)


def test_repeating_offline_status_creates_no_second_alert(
    service: DeviceService, repository: InMemoryDeviceRepository, device: DeviceCreate
) -> None:
    service.register(device)
    service.update_status(device.device_id, "offline")
    first_alerts = repository.list_alerts()
    assert len(first_alerts) == 1

    service.update_status(device.device_id, "offline")

    assert repository.list_alerts() == first_alerts

import asyncio

import pytest

from app.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError
from app.models.device import Device, DeviceStatus
from app.repositories.memory import InMemoryDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


@pytest.fixture
def service() -> DeviceService:
    return DeviceService(InMemoryDeviceRepository())


def make_device(
    device_id: str,
    device_type: str,
    status: DeviceStatus = DeviceStatus.ONLINE,
) -> Device:
    return Device(
        device_id=device_id,
        name=f"{device_type.title()} {device_id}",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=status,
    )


def test_empty_device_summary(service: DeviceService) -> None:
    assert service.get_device_summary() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_populated_summary_counts_and_sorts_unique_types(
    service: DeviceService,
) -> None:
    service.register_device(make_device("RTR-101", "router"))
    service.register_device(make_device("SW-102", "switch"))
    service.register_device(make_device("RTR-103", "router"))
    service.update_status("RTR-103", DeviceStatus.OFFLINE)

    assert service.get_device_summary() == {
        "total_devices": 3,
        "online_count": 2,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_duplicate_device_raises_domain_exception(service: DeviceService) -> None:
    device = make_device("RTR-101", "router")
    service.register_device(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register_device(device)


def test_missing_device_raises_domain_exception(service: DeviceService) -> None:
    with pytest.raises(DeviceNotFoundError):
        service.get_device("missing")


def test_repeated_offline_update_creates_one_alert(service: DeviceService) -> None:
    service.register_device(make_device("RTR-101", "router"))
    service.update_status("RTR-101", DeviceStatus.OFFLINE)
    service.update_status("RTR-101", DeviceStatus.OFFLINE)

    assert len(service.list_alerts()) == 1


def test_simulated_probe_returns_expected_result() -> None:
    result = asyncio.run(simulate_device_probe("RTR-101"))

    assert result == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }

import asyncio
from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, get_session
from app.db.models import AlertRow, DeviceRow
from app.exceptions import DeviceAlreadyExistsError, DeviceNotFoundError
from app.models.device import Device, DeviceStatus
from app.repositories.analytics import get_device_analytics
from app.repositories.contracts import DEFAULT_PAGE_SIZE
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe
from scripts.seed_alerts import backup_database, remove_demo_alerts, seed_demo_alerts
from scripts.seed_devices import seed_demo_devices


@pytest.fixture
def session_factory(tmp_path) -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test_netpulse.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture
def service(session_factory: sessionmaker[Session]) -> Generator[DeviceService, None, None]:
    with session_factory() as session:
        yield DeviceService(SQLAlchemyDeviceRepository(session))
        session.commit()


def make_device(device_id: str, device_type: str = "router") -> Device:
    return Device(
        device_id=device_id,
        name=f"{device_type.title()} {device_id}",
        device_type=device_type,
        ip_address="192.168.10.1",
        status=DeviceStatus.ONLINE,
    )


def test_create_read_update_and_summary(service: DeviceService) -> None:
    service.register_device(make_device("RTR-101"))
    service.register_device(make_device("SW-102", "switch"))
    assert service.get_device("RTR-101").name == "Router RTR-101"
    service.update_status("RTR-101", DeviceStatus.OFFLINE)
    assert service.get_device_summary() == {
        "total_devices": 2,
        "online_count": 1,
        "offline_count": 1,
        "device_types": ["router", "switch"],
    }


def test_duplicate_and_missing_errors(service: DeviceService) -> None:
    device = make_device("RTR-101")
    service.register_device(device)
    with pytest.raises(DeviceAlreadyExistsError):
        service.register_device(device)
    with pytest.raises(DeviceNotFoundError):
        service.get_device("missing")


def test_online_to_offline_creates_one_alert(service: DeviceService) -> None:
    service.register_device(make_device("RTR-101"))
    service.update_status("RTR-101", DeviceStatus.OFFLINE)
    service.update_status("RTR-101", DeviceStatus.OFFLINE)
    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == "RTR-101"


def test_status_and_alert_rollback_together(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    with session_factory() as setup_session:
        setup_service = DeviceService(SQLAlchemyDeviceRepository(setup_session))
        setup_service.register_device(make_device("RTR-101"))
        setup_session.commit()

    monkeypatch.setattr("app.db.database.SessionLocal", session_factory)
    transaction_dependency = get_session()
    session = next(transaction_dependency)
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.update_status("RTR-101", DeviceStatus.OFFLINE)
    with pytest.raises(RuntimeError, match="injected failure"):
        transaction_dependency.throw(RuntimeError("injected failure"))

    with session_factory() as check_session:
        device = check_session.get(DeviceRow, "RTR-101")
        alerts = check_session.scalars(select(AlertRow)).all()
        assert device is not None and device.status == DeviceStatus.ONLINE.value
        assert alerts == []
def test_data_persists_across_sessions(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as first_session:
        DeviceService(SQLAlchemyDeviceRepository(first_session)).register_device(
            make_device("RTR-201")
        )
        first_session.commit()
    with session_factory() as second_session:
        assert second_session.get(DeviceRow, "RTR-201") is not None


def test_simulated_probe() -> None:
    assert asyncio.run(simulate_device_probe("RTR-101")) == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }


def test_list_filters_and_pagination(service: DeviceService) -> None:
    for index in reversed(range(DEFAULT_PAGE_SIZE + 3)):
        device = make_device(f"R-{index:02}")
        device.name = f"Branch Router {index:02}"
        device.ip_address = f"192.0.2.{index}"
        service.register_device(device)
    special = make_device("S-01", "Switch")
    special.name = "Lab_100% switch"
    special.status = DeviceStatus.OFFLINE
    service.register_device(special)

    assert len(service.list_devices()) == DEFAULT_PAGE_SIZE + 4
    assert len(service.list_devices(offset=0)) == DEFAULT_PAGE_SIZE
    assert [device.device_id for device in service.list_devices(offset=1, limit=2)] == [
        "R-01",
        "R-02",
    ]
    assert [
        device.device_id
        for device in service.list_devices(
            status=DeviceStatus.ONLINE, device_type="router", search="BRANCH ROUTER 02"
        )
    ] == ["R-02"]
    assert [device.device_id for device in service.list_devices(search="192.0.2.0")] == ["R-00"]
    assert [device.device_id for device in service.list_devices(search="r-00")] == ["R-00"]
    assert service.list_devices(device_type="switch", search="_100%") == [special]
    assert service.list_devices(search="%missing%") == []
    assert service.get_device_summary()["total_devices"] == DEFAULT_PAGE_SIZE + 4


def test_analytics_on_empty_database(session_factory) -> None:
    with session_factory() as session:
        analytics = get_device_analytics(session)
        assert analytics.total_devices == analytics.total_alerts == 0
        assert analytics.online_count == analytics.offline_count == 0
        assert analytics.counts_by_type == analytics.alert_counts_by_device == []
        assert analytics.repeated_alert_devices == analytics.latest_alerts == []


def test_analytics_grouped_counts_joins_and_latest_alerts(session_factory) -> None:
    now = datetime.now(timezone.utc)
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register_device(make_device("RTR-01", "Router"))
        offline = make_device("RTR-02")
        offline.status = DeviceStatus.OFFLINE
        service.register_device(offline)
        service.register_device(make_device("SW-01", "switch"))

        session.add_all(
            [
                AlertRow(
                    device_id="RTR-01" if index < 4 else "RTR-02",
                    message=f"Alert {index}",
                    created_at=now - timedelta(minutes=5 - min(index, 4)),
                )
                for index in range(6)
            ]
        )
    with session_factory() as session:
        analytics = get_device_analytics(session)
        assert (analytics.total_devices, analytics.online_count, analytics.offline_count) == (3, 2, 1)
        assert [counts.model_dump() for counts in analytics.counts_by_type] == [
            {"device_type": "router", "total_devices": 2, "online_count": 1, "offline_count": 1},
            {"device_type": "switch", "total_devices": 1, "online_count": 1, "offline_count": 0},
        ]
        assert {item.status: item.device_count for item in analytics.counts_by_status} == {
            "online": 2,
            "offline": 1,
        }
        assert analytics.total_alerts == 6
        assert [(item.device_id, item.alert_count) for item in analytics.alert_counts_by_device] == [
            ("RTR-01", 4),
            ("RTR-02", 2),
            ("SW-01", 0),
        ]
        assert [(item.device_id, item.alert_count) for item in analytics.repeated_alert_devices] == [
            ("RTR-01", 4),
            ("RTR-02", 2),
        ]
        assert [item.message for item in analytics.latest_alerts] == [
            "Alert 5",
            "Alert 4",
            "Alert 3",
            "Alert 2",
            "Alert 1",
        ]
        assert analytics.latest_alerts[0].device_name == "Router RTR-02"
        assert analytics.latest_alerts[0].created_at.tzinfo is timezone.utc


def test_demo_seeds_are_repeatable_and_preserve_existing_records(session_factory, tmp_path) -> None:
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        legacy_id = make_device("existing-original-id")
        legacy_id.name = "Cisco-Core-Router-01"
        service.register_device(legacy_id)
        service.update_status(legacy_id.device_id, DeviceStatus.OFFLINE)
        assert seed_demo_devices(session) == (14, 1)
        assert seed_demo_devices(session) == (0, 15)

    backup_path = backup_database(tmp_path / "test_netpulse.db")
    backup_engine = create_engine(f"sqlite:///{backup_path}")
    try:
        with Session(backup_engine) as session:
            backup_analytics = get_device_analytics(session)
            assert backup_analytics.total_devices == 15
            assert backup_analytics.total_alerts == 1
    finally:
        backup_engine.dispose()

    with session_factory.begin() as session:
        alert_ids, skipped = seed_demo_alerts(session)
        assert len(alert_ids) == 4 and skipped == 0
        assert seed_demo_alerts(session) == ([], 4)
        analytics = get_device_analytics(session)
        assert (analytics.total_devices, analytics.online_count, analytics.offline_count) == (15, 10, 5)
        assert analytics.total_alerts == 5
        assert len(analytics.repeated_alert_devices) == 1
        assert analytics.repeated_alert_devices[0].alert_count == 2
        assert remove_demo_alerts(session) == 4
        assert remove_demo_alerts(session) == 0
        assert get_device_analytics(session).total_alerts == 1
        assert session.get(DeviceRow, legacy_id.device_id).status == "offline"


def test_concurrent_duplicate_and_offline_writes(session_factory) -> None:
    start = Barrier(2)

    def register() -> str:
        try:
            with session_factory.begin() as session:
                service = DeviceService(SQLAlchemyDeviceRepository(session))
                start.wait(timeout=5)
                service.register_device(make_device("RTR-101"))
        except DeviceAlreadyExistsError:
            return "already registered"
        return "registered"

    def make_offline() -> DeviceStatus:
        with session_factory.begin() as session:
            service = DeviceService(SQLAlchemyDeviceRepository(session))
            # Retain an earlier ORM view so the write must read back the live state.
            original = session.get(DeviceRow, "RTR-101")
            assert original.status == "online"
            start.wait(timeout=5)
            return service.update_status("RTR-101", DeviceStatus.OFFLINE).status

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: register(), range(2))) == ["already registered", "registered"]
        assert list(pool.map(lambda _: make_offline(), range(2))) == [DeviceStatus.OFFLINE] * 2
    with session_factory() as session:
        assert get_device_analytics(session).total_alerts == 1


def test_inventory_query_and_analytics_response(api_client, api_session_factory) -> None:
    with api_session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register_device(make_device("RTR-01"))
        service.register_device(make_device("SW-01", "switch"))
        service.update_status("RTR-01", DeviceStatus.OFFLINE)

    response = api_client.get(
        "/devices", params={"status": "offline", "device_type": "router", "search": "rtr"}
    )
    assert response.status_code == 200
    assert [item["device_id"] for item in response.json()] == ["RTR-01"]
    for invalid in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert api_client.get("/devices", params=invalid).status_code == 422

    response = api_client.get("/analytics/devices")
    assert response.status_code == 200
    result = response.json()
    assert result["total_devices"] == 2
    assert result["total_alerts"] == 1
    assert result["repeated_alert_devices"] == []
    assert result["latest_alerts"][0]["device_id"] == "RTR-01"
    assert result["latest_alerts"][0]["created_at"].endswith("Z")

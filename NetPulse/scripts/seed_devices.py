"""Add the 15 Hands-on 5 devices with stable IDs."""

from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.db.models import AlertRow, DeviceRow
from app.logging_config import configure_logging
from app.models.device import Device, DeviceStatus
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import DeviceService

DEMO_DEVICES = (
    ("DEMO-RTR-01", "Cisco-Core-Router-01", "router", "192.168.60.11", DeviceStatus.ONLINE),
    ("DEMO-RTR-02", "Branch-Router-02", "router", "192.168.60.12", DeviceStatus.OFFLINE),
    ("DEMO-RTR-03", "Office-Router-03", "router", "192.168.60.13", DeviceStatus.ONLINE),
    ("DEMO-RTR-04", "Edge-Router-04", "router", "192.168.60.14", DeviceStatus.ONLINE),
    ("DEMO-RTR-05", "Lab-Router-05", "router", "192.168.60.15", DeviceStatus.OFFLINE),
    ("DEMO-SW-01", "Cisco-Edge-Switch-01", "switch", "10.20.60.21", DeviceStatus.ONLINE),
    ("DEMO-SW-02", "Floor-Switch-02", "switch", "10.20.60.22", DeviceStatus.ONLINE),
    ("DEMO-SW-03", "Branch-Switch-03", "switch", "10.20.60.23", DeviceStatus.OFFLINE),
    ("DEMO-SW-04", "Lab-Switch-04", "switch", "10.20.60.24", DeviceStatus.ONLINE),
    ("DEMO-SW-05", "Access-Switch-05", "switch", "10.20.60.25", DeviceStatus.ONLINE),
    ("DEMO-SRV-01", "App-Server-01", "server", "172.16.60.31", DeviceStatus.ONLINE),
    ("DEMO-SRV-02", "Database-Server-02", "server", "172.16.60.32", DeviceStatus.ONLINE),
    ("DEMO-SRV-03", "Backup-Server-03", "server", "172.16.60.33", DeviceStatus.OFFLINE),
    ("DEMO-SRV-04", "File-Server-04", "server", "172.16.60.34", DeviceStatus.ONLINE),
    ("DEMO-SRV-05", "Monitoring-Server-05", "server", "172.16.60.35", DeviceStatus.ONLINE),
)


def seed_demo_devices(session: Session) -> tuple[int, int]:
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    existing = service.list_devices()
    ids = {device.device_id for device in existing}
    names = {device.name.casefold() for device in existing}
    addresses = {device.ip_address for device in existing}
    inserted = 0
    for device_id, name, device_type, ip_address, status in DEMO_DEVICES:
        if device_id in ids or name.casefold() in names or ip_address in addresses:
            continue
        service.register_device(Device(device_id, name, device_type, ip_address, status))
        inserted += 1
    return inserted, len(DEMO_DEVICES) - inserted


def main() -> None:
    configure_logging()
    Base.metadata.create_all(engine, tables=[DeviceRow.__table__, AlertRow.__table__])
    with SessionLocal.begin() as session:
        # The SQLite reservation keeps the existence check and inserts together.
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        inserted, skipped = seed_demo_devices(session)
    print(f"Devices inserted: {inserted}, skipped: {skipped}")


if __name__ == "__main__":
    main()

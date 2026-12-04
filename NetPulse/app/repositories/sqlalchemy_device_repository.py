from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.exceptions import DeviceAlreadyExistsError
from app.models.device import Alert, Device, DeviceStatus
from app.repositories.contracts import DEFAULT_PAGE_SIZE


class SQLAlchemyDeviceRepository:
    """Persist domain objects using the request's SQLAlchemy session."""

    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _to_device(row: DeviceRow) -> Device:
        return Device(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=DeviceStatus(row.status),
        )

    @staticmethod
    def _to_alert(row: AlertRow) -> Alert:
        return Alert(
            device_id=row.device_id,
            message=row.message,
            created_at=row.created_at,
        )

    def add_device(self, device: Device) -> Device:
        result = self.session.execute(
            insert(DeviceRow)
            .values(
                device_id=device.device_id,
                name=device.name,
                device_type=device.device_type,
                ip_address=device.ip_address,
                status=device.status.value,
            )
            .on_conflict_do_nothing(index_elements=[DeviceRow.device_id])
        )
        if result.rowcount == 0:
            raise DeviceAlreadyExistsError(device.device_id)
        return device

    def get_device(self, device_id: str) -> Device | None:
        row = self.session.get(DeviceRow, device_id, populate_existing=True)
        return self._to_device(row) if row is not None else None

    def list_devices(
        self,
        *,
        status: DeviceStatus | None = None,
        device_type: str | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Device]:
        query = select(DeviceRow).order_by(DeviceRow.device_id)
        if status is not None:
            query = query.where(DeviceRow.status == status.value)
        if device_type is not None:
            query = query.where(
                func.lower(func.trim(DeviceRow.device_type)) == device_type.strip().lower()
            )
        if search and (term := search.strip()):
            query = query.where(
                or_(
                    DeviceRow.device_id.icontains(term, autoescape=True),
                    DeviceRow.name.icontains(term, autoescape=True),
                    DeviceRow.ip_address.icontains(term, autoescape=True),
                )
            )
        if offset is not None:
            query = query.offset(offset)
            if limit is None:
                limit = DEFAULT_PAGE_SIZE
        if limit is not None:
            query = query.limit(limit)
        rows = self.session.scalars(query)
        return [self._to_device(row) for row in rows]

    def update_device_status(
        self, device_id: str, status: DeviceStatus
    ) -> tuple[Device, DeviceStatus] | None:
        other_status = (
            DeviceStatus.OFFLINE if status == DeviceStatus.ONLINE else DeviceStatus.ONLINE
        )
        # Start with a conditional write so concurrent updates cannot both
        # report the same transition. Read back under the same transaction.
        result = self.session.execute(
            update(DeviceRow)
            .where(DeviceRow.device_id == device_id, DeviceRow.status == other_status.value)
            .values(status=status.value),
            execution_options={"synchronize_session": False},
        )
        device = self.get_device(device_id)
        if device is None:
            return None
        previous_status = other_status if result.rowcount else device.status
        return device, previous_status

    def add_alert(self, alert: Alert) -> Alert:
        self.session.add(
            AlertRow(
                device_id=alert.device_id,
                message=alert.message,
                created_at=alert.created_at,
            )
        )
        self.session.flush()
        return alert

    def list_alerts(self) -> list[Alert]:
        rows = self.session.scalars(select(AlertRow).order_by(AlertRow.id))
        return [self._to_alert(row) for row in rows]

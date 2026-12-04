from datetime import timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models.analytics import (
    DeviceAlertCount,
    DeviceAnalyticsResponse,
    DeviceStatusCount,
    DeviceTypeCounts,
    LatestAlert,
)
from app.models.device import DeviceStatus

LATEST_ALERT_LIMIT = 5


def get_device_analytics(session: Session) -> DeviceAnalyticsResponse:
    connection = session.connection()
    # In sqlite3 legacy transaction mode SELECT does not establish a snapshot.
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")

    device_type = func.lower(func.trim(DeviceRow.device_type))
    type_totals: dict[str, DeviceTypeCounts] = {}
    status_totals = {status.value: 0 for status in DeviceStatus}

    for type_name, status, count in session.execute(
        select(device_type, DeviceRow.status, func.count())
        .group_by(device_type, DeviceRow.status)
        .order_by(device_type, DeviceRow.status)
    ):
        if type_name not in type_totals:
            type_totals[type_name] = DeviceTypeCounts(device_type=type_name)
        totals = type_totals[type_name]
        totals.total_devices += count
        status_totals[status] = status_totals.get(status, 0) + count
        if status == DeviceStatus.ONLINE.value:
            totals.online_count = count
        elif status == DeviceStatus.OFFLINE.value:
            totals.offline_count = count

    count_alerts = func.count(AlertRow.id).label("alert_count")
    counts = select(DeviceRow.device_id, DeviceRow.name, count_alerts).group_by(
        DeviceRow.device_id, DeviceRow.name
    )
    counts_by_device = session.execute(
        counts.outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id).order_by(
            DeviceRow.device_id
        )
    )
    repeat_counts = session.execute(
        counts.join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
        .having(count_alerts > 1)
        .order_by(count_alerts.desc(), DeviceRow.device_id)
    )

    recent = (
        select(AlertRow.id, AlertRow.device_id, AlertRow.message, AlertRow.created_at)
        .order_by(AlertRow.created_at.desc(), AlertRow.id.desc())
        .limit(LATEST_ALERT_LIMIT)
        .subquery()
    )
    latest_alert_rows = session.execute(
        select(
            recent.c.id,
            recent.c.device_id,
            func.coalesce(DeviceRow.name, recent.c.device_id),
            recent.c.message,
            recent.c.created_at,
        )
        .outerjoin(DeviceRow, DeviceRow.device_id == recent.c.device_id)
        .order_by(recent.c.created_at.desc(), recent.c.id.desc())
    )

    return DeviceAnalyticsResponse(
        total_devices=sum(status_totals.values()),
        online_count=status_totals[DeviceStatus.ONLINE.value],
        offline_count=status_totals[DeviceStatus.OFFLINE.value],
        counts_by_type=list(type_totals.values()),
        counts_by_status=[
            DeviceStatusCount(status=status, device_count=count)
            for status, count in status_totals.items()
        ],
        total_alerts=session.scalar(select(func.count()).select_from(AlertRow)) or 0,
        alert_counts_by_device=[
            DeviceAlertCount(device_id=device_id, device_name=name, alert_count=count)
            for device_id, name, count in counts_by_device
        ],
        repeated_alert_devices=[
            DeviceAlertCount(device_id=device_id, device_name=name, alert_count=count)
            for device_id, name, count in repeat_counts
        ],
        latest_alerts=[
            LatestAlert(
                id=alert_id,
                device_id=device_id,
                device_name=name,
                message=message,
                created_at=created_at.replace(tzinfo=timezone.utc),
            )
            for alert_id, device_id, name, message, created_at in latest_alert_rows
        ],
    )

"""Back up SQLite, then add or remove the four Hands-on 7 demo alerts."""

import argparse
from collections.abc import Sequence
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3

from sqlalchemy import delete, inspect, select
from sqlalchemy.orm import Session

from app.db.database import SessionLocal, engine
from app.db.models import AlertRow, DeviceRow
from scripts.seed_devices import DEMO_DEVICES

DEMO_MESSAGES = (
    "[NetPulse demo 7 #1] Missed heartbeat",
    "[NetPulse demo 7 #2] Repeated missed heartbeat",
    "[NetPulse demo 7 #3] Network connection interrupted",
    "[NetPulse demo 7 #4] Service endpoint unavailable",
)


def backup_database(db_path: Path) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_path = db_path.with_name(f"{db_path.stem}.before-demo-alerts-{timestamp}.sqlite3")
    with closing(sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)) as source:
        with closing(sqlite3.connect(backup_path)) as destination:
            source.backup(destination)
    return backup_path


def seed_demo_alerts(session: Session) -> tuple[list[int], int]:
    existing = set(
        session.scalars(select(AlertRow.message).where(AlertRow.message.in_(DEMO_MESSAGES)))
    )
    devices = session.execute(
        select(DeviceRow.device_id, DeviceRow.ip_address).order_by(DeviceRow.device_id)
    ).all()
    if not devices:
        raise ValueError("Register or seed at least one device before seeding alerts.")

    demo_addresses = {demo[3] for demo in DEMO_DEVICES}
    targets = [device_id for device_id, address in devices if address in demo_addresses]
    if not targets:
        targets = [device_id for device_id, _ in devices]
    target_positions = (0, 0, 1, 2)
    now = datetime.now(timezone.utc)
    created = []
    for index, message in enumerate(DEMO_MESSAGES):
        if message in existing:
            continue
        target = targets[target_positions[index] % len(targets)]
        alert = AlertRow(
            device_id=target,
            message=message,
            created_at=now - timedelta(minutes=len(DEMO_MESSAGES) - index - 1),
        )
        session.add(alert)
        created.append(alert)
    session.flush()
    return [alert.id for alert in created], len(existing)


def remove_demo_alerts(session: Session) -> int:
    result = session.execute(delete(AlertRow).where(AlertRow.message.in_(DEMO_MESSAGES)))
    return result.rowcount


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cleanup", action="store_true", help="Remove only the demo alerts.")
    args = parser.parse_args(argv)
    db_path = Path(engine.url.database or "").resolve()
    if not db_path.is_file() or not inspect(engine).has_table(AlertRow.__tablename__):
        parser.error("An existing NetPulse SQLite database with an alerts table is required.")

    # Reserve the write transaction before the backup so each backup reflects
    # the database immediately before this operation, including WAL contents.
    with SessionLocal.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        backup_path = backup_database(db_path)
        print(f"Backup saved to {backup_path}")
        if args.cleanup:
            removed = remove_demo_alerts(session)
        else:
            try:
                inserted, skipped = seed_demo_alerts(session)
            except ValueError as exc:
                parser.error(str(exc))
    if args.cleanup:
        print(f"Demo alerts removed: {removed}")
    else:
        print(f"Demo alerts inserted: {len(inserted)}, skipped: {skipped}, new IDs: {inserted}")


if __name__ == "__main__":
    main()

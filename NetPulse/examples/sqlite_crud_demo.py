from tempfile import TemporaryDirectory
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow


def main() -> None:
    with TemporaryDirectory(prefix="netpulse-crud-") as temp_dir:
        database_path = Path(temp_dir) / "crud_demo.db"
        engine = create_engine(f"sqlite:///{database_path}")
        Base.metadata.create_all(bind=engine)
        with Session(engine) as session:
            session.add(
                DeviceRow(
                    device_id="DEMO-001",
                    name="Demo Router",
                    device_type="router",
                    ip_address="192.168.50.1",
                    status="online",
                )
            )
            session.commit()
            print("Create: added DEMO-001")

            device = session.get(DeviceRow, "DEMO-001")
            print(f"Read: found {device.name if device else 'no device'}")

            if device is not None:
                device.status = "offline"
                session.commit()
                print("Update: set DEMO-001 offline")
                session.delete(device)
                session.commit()
            print("Delete: removed DEMO-001 with session.delete()")
        engine.dispose()


if __name__ == "__main__":
    main()

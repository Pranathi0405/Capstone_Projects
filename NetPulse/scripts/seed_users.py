import os

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.db.database import Base, SessionLocal, engine
from app.db.models import UserRow
from app.models.auth import UserRole
from app.security import hash_password


def seed_demo_users(
    session: Session, *, admin_password: str | None, viewer_password: str | None
) -> tuple[int, int]:
    passwords = {UserRole.ADMIN: admin_password, UserRole.VIEWER: viewer_password}
    existing = set(
        session.scalars(select(UserRow.username).where(UserRow.username.in_(list(passwords))))
    )
    new_accounts = []
    for role, password in passwords.items():
        if role.value in existing:
            continue
        if not password or not password.strip() or not 12 <= len(password) <= 256:
            raise ValueError(f"Set DEMO_{role.name}_PASSWORD locally to 12–256 characters")
        new_accounts.append(
            {"username": role.value, "role": role.value, "hashed_password": hash_password(password)}
        )

    inserted = 0
    if new_accounts:
        result = session.execute(
            insert(UserRow)
            .values(new_accounts)
            .on_conflict_do_nothing(index_elements=[UserRow.username])
        )
        inserted = result.rowcount
    return inserted, len(passwords) - inserted


def main() -> None:
    Base.metadata.create_all(bind=engine)
    try:
        with SessionLocal.begin() as session:
            inserted, skipped = seed_demo_users(
                session,
                admin_password=os.getenv("DEMO_ADMIN_PASSWORD"),
                viewer_password=os.getenv("DEMO_VIEWER_PASSWORD"),
            )
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print(f"Demo users inserted: {inserted}. Already present: {skipped}.")


if __name__ == "__main__":
    main()

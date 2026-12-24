from __future__ import annotations

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.engine import create_database
from app.db.session import create_session_factory
from app.models import User

PASSWORD = "A secure E2E synthetic password 2026!"


def main() -> None:
    settings = Settings()
    database = create_database(settings)
    session = create_session_factory(database)()
    try:
        for username, role, active in (
            ("e2e-employee", "EMPLOYEE", True),
            ("e2e-manager", "MANAGER", True),
            ("e2e-hr", "HR", True),
            ("e2e-admin", "ADMIN", True),
            ("e2e-inactive", "EMPLOYEE", False),
        ):
            if session.scalar(select(User).where(User.username == username)) is None:
                session.add(
                    User(
                        username=username,
                        password_hash=hash_password(PASSWORD),
                        role_code=role,
                        is_active=active,
                    )
                )
        session.commit()
    finally:
        session.close()
        database.engine.dispose()


if __name__ == "__main__":
    main()
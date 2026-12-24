from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.auth.service import change_role, deactivate_user
from app.core.config import Settings
from app.db.engine import create_database
from app.db.session import create_session_factory
from app.models import User
from app.services.audit import write_audit


def _password() -> str:
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm password: "):
        raise ValueError("Passwords do not match.")
    return password


def _open_session(settings: Settings):
    database = create_database(settings)
    return database, create_session_factory(database)()


def bootstrap_admin(settings: Settings, username: str) -> None:
    database, session = _open_session(settings)
    try:
        user = session.scalar(select(User).where(User.username == username))
        if user is None or user.role_code != "ADMIN":
            raise ValueError("Selected user is not an approved administrator.")
        if user.is_active or user.password_hash is not None:
            raise ValueError("Administrator bootstrap was already completed for this account.")
        user.password_hash = hash_password(_password())
        user.is_active = True
        user.token_version += 1
        write_audit(
            session,
            action="AUTH_ACCOUNT_ACTIVATED",
            outcome="SUCCESS",
            resource_type="user",
            actor_user_id=user.id,
            resource_id=user.id,
            metadata={"method": "local_bootstrap"},
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        database.engine.dispose()


def activate_user(settings: Settings, username: str) -> None:
    database, session = _open_session(settings)
    try:
        user = session.scalar(select(User).where(User.username == username))
        if user is None:
            raise ValueError("Selected user does not exist.")
        if user.is_active or user.password_hash is not None:
            raise ValueError("Selected user is already activated.")
        user.password_hash = hash_password(_password())
        user.is_active = True
        user.token_version += 1
        write_audit(
            session,
            action="AUTH_ACCOUNT_ACTIVATED",
            outcome="SUCCESS",
            resource_type="user",
            actor_user_id=user.id,
            resource_id=user.id,
            metadata={"method": "local_activation"},
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        database.engine.dispose()


def deactivate(settings: Settings, username: str) -> None:
    database, session = _open_session(settings)
    try:
        user = session.scalar(select(User).where(User.username == username))
        if user is None or not user.is_active:
            raise ValueError("Selected user is not active.")
        if input(f"Type DEACTIVATE to deactivate {username}: ") != "DEACTIVATE":
            raise ValueError("Deactivation was not confirmed.")
        deactivate_user(session, user=user, request_id=None)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        database.engine.dispose()


def set_role(settings: Settings, username: str, role_code: str) -> None:
    database, session = _open_session(settings)
    try:
        user = session.scalar(select(User).where(User.username == username))
        if user is None:
            raise ValueError("Selected user does not exist.")
        if input(f"Type CHANGE ROLE to set {username} to {role_code}: ") != "CHANGE ROLE":
            raise ValueError("Role change was not confirmed.")
        change_role(session, user=user, role_code=role_code, request_id=None)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        database.engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Company AI local account bootstrap and activation"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("bootstrap-admin", "activate-user", "deactivate-user", "set-role"):
        item = commands.add_parser(command)
        item.add_argument("--username", required=True)
        if command == "set-role":
            item.add_argument(
                "--role", choices=["EMPLOYEE", "MANAGER", "HR", "ADMIN"], required=True
            )
    args = parser.parse_args()
    try:
        if args.command == "bootstrap-admin":
            bootstrap_admin(Settings(), args.username)
        elif args.command == "activate-user":
            activate_user(Settings(), args.username)
        elif args.command == "deactivate-user":
            deactivate(Settings(), args.username)
        else:
            set_role(Settings(), args.username, args.role)
    except ValueError as error:
        print(f"Account operation failed: {error}", file=sys.stderr)
        return 1
    print("Account operation completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

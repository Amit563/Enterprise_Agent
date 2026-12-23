from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text

from app.datasets.generator import DatasetConfig, generate_to_directory
from app.db.engine import create_database
from app.models import (
    Department,
    Document,
    Employee,
    EmployeeSalary,
    ITTicket,
    LeaveBalance,
    LeaveRequest,
    LeaveType,
    User,
)

# ruff: noqa: E501


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate_datasets(settings, overwrite: bool = False) -> dict[str, object]:
    settings.ensure_storage_directories()
    return generate_to_directory(settings.resolved_storage_root / "datasets" / "phase_3_seed", DatasetConfig(), overwrite)


def seed_database(settings: object) -> dict[str, int]:
    from app.core.config import Settings
    if not isinstance(settings, Settings):
        raise TypeError("settings must be Settings")
    source = settings.resolved_storage_root / "datasets" / "phase_3_seed"
    if not (source / "manifest.json").is_file():
        raise FileNotFoundError("Generate datasets before seeding the database.")
    database = create_database(settings)
    from app.db.session import create_session_factory
    session = create_session_factory(database)()
    try:
        if session.execute(text("SELECT COUNT(*) FROM users")).scalar_one() != 0:
            raise RuntimeError("Database already contains data; seed will not overwrite records.")
        def load(name: str) -> list[dict[str, object]]:
            return json.loads((source / f"{name}.json").read_text(encoding="utf-8"))
        departments = {item["code"]: Department(code=item["code"], name=item["name"]) for item in load("departments")}
        session.add_all(departments.values())
        session.flush()
        employees: dict[str, Employee] = {}
        for item in load("employees"):
            user = User(username=item["username"], role_code=item["role_code"], is_active=False)
            session.add(user)
            session.flush()
            employee = Employee(user_id=user.id, employee_number=item["employee_number"], department_id=departments[item["department_code"]].id, first_name=item["first_name"], last_name=item["last_name"], email=item["email"], job_title=item["job_title"], status="ACTIVE", hire_date=datetime.fromisoformat(item["hire_date"]).date())
            session.add(employee)
            employees[item["employee_number"]] = employee
        session.flush()
        for item in load("employees"):
            if item["manager_employee_number"]:
                employees[item["employee_number"]].manager_id = employees[item["manager_employee_number"]].id
        for index, department in enumerate(departments.values()):
            department.manager_employee_id = employees[f"EMP-{index + 1:03d}"].id
        for item in load("employees"):
            session.add(EmployeeSalary(employee_id=employees[item["employee_number"]].id, amount_cents=item["salary_cents"], currency="USD", effective_start=datetime.fromisoformat(item["hire_date"]).date(), is_current=True))
        leave_types = {item["code"]: LeaveType(**item) for item in load("leave_types")}
        session.add_all(leave_types.values())
        session.flush()
        for employee in employees.values():
            for leave_type in leave_types.values():
                session.add(LeaveBalance(employee_id=employee.id, leave_type_id=leave_type.id, year=2026, allocated_minutes=leave_type.annual_entitlement_minutes, used_minutes=0, pending_minutes=0))
        for item in load("leave_requests"):
            session.add(LeaveRequest(employee_id=employees[item["employee_number"]].id, leave_type_id=leave_types[item["leave_type_code"]].id, start_date=datetime.fromisoformat(item["start_date"]).date(), end_date=datetime.fromisoformat(item["end_date"]).date(), requested_minutes=item["requested_minutes"], reason=item["reason"], status=item["status"]))
        for item in load("tickets"):
            status = item["status"]
            created_at = datetime.now(UTC)
            session.add(
                ITTicket(
                    ticket_number=item["ticket_number"],
                    requester_employee_id=employees[item["requester_employee_number"]].id,
                    department_id=departments[item["department_code"]].id,
                    category=item["category"],
                    priority=item["priority"],
                    status=status,
                    title=item["title"],
                    description=item["description"],
                    created_at=created_at,
                    updated_at=created_at,
                    closed_at=created_at if status == "CLOSED" else None,
                )
            )
        for item in load("documents"):
            document_path = source / "documents" / f"{item['document_key']}.md"
            session.add(Document(document_key=item["document_key"], title=item["title"], domain=item["domain"], classification=item["classification"], owner_department_id=departments[item["domain"]].id, status="PUBLISHED", version=int(item["version"]), effective_date=datetime.fromisoformat(item["effective_date"]).date(), storage_path=str(document_path.relative_to(settings.resolved_storage_root)).replace("\\", "/"), checksum_sha256=_sha256(document_path)))
        session.commit()
        return {"departments": 4, "users": 30, "employees": 30, "employee_salaries": 30, "leave_types": 2, "leave_balances": 60, "leave_requests": 80, "it_tickets": 120, "documents": 14}
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        database.engine.dispose()


def validate_database(settings) -> dict[str, object]:
    database = create_database(settings)
    try:
        with database.engine.connect() as connection:
            integrity = connection.execute(text("PRAGMA integrity_check")).scalar_one()
            foreign_keys = connection.execute(text("PRAGMA foreign_key_check")).all()
            counts = {name: connection.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar_one() for name in ("departments", "employees", "employee_salaries", "leave_requests", "it_tickets", "documents")}
            if integrity != "ok" or foreign_keys or counts != {"departments": 4, "employees": 30, "employee_salaries": 30, "leave_requests": 80, "it_tickets": 120, "documents": 14}:
                raise RuntimeError("Database validation failed.")
            return {"status": "passed", "integrity_check": integrity, "foreign_key_check": [], "counts": counts}
    finally:
        database.engine.dispose()


def backup_database(settings) -> Path:
    source = settings.database_path
    if source is None or not source.is_file():
        raise FileNotFoundError("The configured application database does not exist.")
    target_dir = settings.resolved_storage_root / "backups"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"company_ai_{datetime.now(UTC):%Y%m%dT%H%M%SZ}.db"
    with sqlite3.connect(source) as source_connection, sqlite3.connect(target) as target_connection:
        source_connection.backup(target_connection)
    with sqlite3.connect(target) as connection:
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            target.unlink(missing_ok=True)
            raise RuntimeError("Backup integrity validation failed.")
    target.with_suffix(".db.sha256").write_text(_sha256(target) + "\n", encoding="utf-8")
    return target


def restore_database(backup: Path, destination: Path, overwrite: bool = False) -> Path:
    checksum_file = backup.with_suffix(".db.sha256")
    if not backup.is_file() or not checksum_file.is_file() or checksum_file.read_text(encoding="utf-8").strip() != _sha256(backup):
        raise RuntimeError("Backup file or checksum validation failed.")
    if destination.exists() and not overwrite:
        raise FileExistsError("Restore destination exists; refusing to overwrite it.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(backup) as source_connection, sqlite3.connect(destination) as target_connection:
        source_connection.backup(target_connection)
    with sqlite3.connect(destination) as connection:
        if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Restored database integrity validation failed.")
    return destination
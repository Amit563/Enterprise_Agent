from __future__ import annotations

from datetime import date

from sqlalchemy import select

from app.auth.passwords import hash_password
from app.core.config import Settings
from app.db.engine import create_database
from app.db.session import create_session_factory
from app.models import Department, Employee, LeaveBalance, LeaveType, User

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
            ("e2e-user-target", "EMPLOYEE", True),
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
        session.flush()
        department = session.scalar(select(Department).where(Department.code == "E2E"))
        if department is None:
            department = Department(code="E2E", name="E2E Department")
            session.add(department)
            session.flush()
        users = {
            item.username: item
            for item in session.scalars(select(User).where(User.username.like("e2e-%"))).all()
        }
        employees: dict[str, Employee] = {}
        for username in ("e2e-manager", "e2e-hr", "e2e-admin", "e2e-user-target", "e2e-employee"):
            employee = session.scalar(
                select(Employee).where(Employee.user_id == users[username].id)
            )
            if employee is None:
                employee = Employee(
                    user_id=users[username].id,
                    employee_number=username.upper(),
                    department_id=department.id,
                    first_name=username.replace("e2e-", "").title(),
                    last_name="E2E",
                    email=f"{username}@example.test",
                    job_title="E2E Tester",
                    status="ACTIVE",
                    hire_date=date(2026, 1, 1),
                )
                session.add(employee)
                session.flush()
            employees[username] = employee
        employees["e2e-employee"].manager_id = employees["e2e-manager"].id
        leave_type = session.scalar(select(LeaveType).where(LeaveType.code == "ANNUAL"))
        if leave_type is None:
            leave_type = LeaveType(
                code="ANNUAL", name="Annual Leave", annual_entitlement_minutes=9_600
            )
            session.add(leave_type)
            session.flush()
        for employee in employees.values():
            exists = session.scalar(
                select(LeaveBalance).where(
                    LeaveBalance.employee_id == employee.id,
                    LeaveBalance.leave_type_id == leave_type.id,
                    LeaveBalance.year == 2027,
                )
            )
            if exists is None:
                session.add(
                    LeaveBalance(
                        employee_id=employee.id,
                        leave_type_id=leave_type.id,
                        year=2027,
                        allocated_minutes=9_600,
                        used_minutes=0,
                        pending_minutes=0,
                    )
                )
        session.commit()
    finally:
        session.close()
        database.engine.dispose()


if __name__ == "__main__":
    main()
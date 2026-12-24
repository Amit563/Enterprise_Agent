from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee


def can_access_employee(
    *, actor_employee_id: str | None, target_employee_id: str, allow_team: bool, session: Session
) -> bool:
    if actor_employee_id == target_employee_id:
        return True
    if not allow_team or actor_employee_id is None:
        return False
    current = target_employee_id
    for _ in range(32):
        manager_id = session.scalar(select(Employee.manager_id).where(Employee.id == current))
        if manager_id is None:
            return False
        if manager_id == actor_employee_id:
            return True
        current = manager_id
    return False

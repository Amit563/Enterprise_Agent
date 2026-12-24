from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Page(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class PageResponse(BaseModel):
    items: list[object]
    limit: int
    offset: int
    total: int


class DepartmentOut(BaseModel):
    id: str
    code: str
    name: str
    is_active: bool
    manager_employee_id: str | None


class DepartmentWrite(BaseModel):
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    manager_employee_id: str | None = None
    is_active: bool = True


class DepartmentPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    manager_employee_id: str | None = None
    is_active: bool | None = None


class DepartmentPageOut(PageResponse):
    items: list[DepartmentOut]


class EmployeeOut(BaseModel):
    id: str
    employee_number: str
    first_name: str
    last_name: str
    email: str
    job_title: str
    status: str
    hire_date: date
    department: DepartmentOut
    manager_employee_id: str | None
    version: int


class EmployeeWrite(BaseModel):
    employee_number: str = Field(min_length=3, max_length=30)
    department_id: str
    manager_id: str | None = None
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=255)
    job_title: str = Field(min_length=1, max_length=120)
    status: Literal["ACTIVE", "INACTIVE"] = "ACTIVE"
    hire_date: date


class EmployeePatch(BaseModel):
    department_id: str | None = None
    manager_id: str | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=80)
    last_name: str | None = Field(default=None, min_length=1, max_length=80)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    job_title: str | None = Field(default=None, min_length=1, max_length=120)
    status: Literal["ACTIVE", "INACTIVE"] | None = None
    version: int = Field(ge=1)


class EmployeePageOut(PageResponse):
    items: list[EmployeeOut]


class SalaryOut(BaseModel):
    amount_cents: int
    currency: str
    effective_start: date
    effective_end: date | None


class LeaveTypeOut(BaseModel):
    id: str
    code: str
    name: str
    annual_entitlement_minutes: int


class LeaveBalanceOut(BaseModel):
    leave_type: LeaveTypeOut
    year: int
    allocated_minutes: int
    used_minutes: int
    pending_minutes: int
    available_minutes: int
    version: int


class LeaveRequestWrite(BaseModel):
    leave_type_id: str
    start_date: date
    end_date: date
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        return value.strip()


class LeaveDecisionWrite(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class LeaveRequestOut(BaseModel):
    id: str
    employee_id: str
    leave_type_id: str
    start_date: date
    end_date: date
    requested_minutes: int
    reason: str
    status: str
    decision_reason: str | None
    decision_by_employee_id: str | None
    version: int


class TicketWrite(BaseModel):
    category: Literal["ACCESS", "HARDWARE", "SOFTWARE"]
    priority: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=4000)


class TicketPatch(BaseModel):
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]
    version: int = Field(ge=1)


class TicketOut(BaseModel):
    id: str
    ticket_number: str
    requester_employee_id: str
    assignee_employee_id: str | None
    category: str
    priority: str
    status: str
    title: str
    description: str
    version: int
    created_at: datetime
    closed_at: datetime | None


class TicketQueueOut(BaseModel):
    id: str
    ticket_number: str
    category: str
    priority: str
    title: str
    created_at: datetime


class NotificationOut(BaseModel):
    id: str
    notification_type: str
    title: str
    body: str
    source: str
    read_at: datetime | None
    created_at: datetime


class UserOut(BaseModel):
    id: str
    username: str
    role_code: str
    is_active: bool
    employee_id: str | None


class RoleWrite(BaseModel):
    role_code: Literal["EMPLOYEE", "MANAGER", "HR", "ADMIN"]


class AuditOut(BaseModel):
    id: str
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    request_id: str | None
    created_at: datetime

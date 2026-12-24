from __future__ import annotations

# ruff: noqa: E501, E701, E702, F401, I001

from datetime import UTC, date, datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import Principal
from app.auth.service import change_role, deactivate_user, revoke_user_sessions
from app.auth.tokens import utcnow
from app.authorization.permissions import Permission
from app.authorization.policies import can_access_employee
from app.models import AuditLog, Department, Employee, EmployeeSalary, ITTicket, LeaveBalance, LeaveRequest, LeaveType, Notification, User
from app.services.audit import write_audit
from app.services.idempotency import IdempotencyConflict, complete, replay_or_create


def fail(code: int, detail: str) -> None:
    raise HTTPException(status_code=code, detail=detail)


def page(session: Session, query, limit: int, offset: int):
    return session.scalars(query.limit(limit).offset(offset)).all()


def notify(session: Session, user_id: str | None, kind: str, title: str, body: str, source: str) -> None:
    if user_id:
        session.add(Notification(recipient_user_id=user_id, notification_type=kind, title=title, body=body, source=source))


def employee_allowed(session: Session, principal: Principal, target_id: str) -> bool:
    return Permission.EMPLOYEE_MANAGE in principal.permissions or can_access_employee(actor_employee_id=principal.employee_id, target_employee_id=target_id, allow_team=Permission.PROFILE_READ_TEAM in principal.permissions, session=session)


def assert_employee_access(session: Session, principal: Principal, target_id: str) -> None:
    if not employee_allowed(session, principal, target_id):
        fail(404, "The requested employee was not found.")


def assert_no_cycle(session: Session, employee_id: str | None, manager_id: str | None) -> None:
    current = manager_id
    for _ in range(32):
        if current is None:
            return
        if current == employee_id:
            fail(409, "The reporting relationship would create a cycle.")
        current = session.scalar(select(Employee.manager_id).where(Employee.id == current))
    fail(409, "The reporting hierarchy is invalid.")


def leave_minutes(start: date, end: date) -> int:
    if end < start:
        fail(422, "End date cannot be before start date.")
    return ((end - start).days + 1) * 480


def leave_request(session: Session, principal: Principal, payload, key: str | None, request_id: str | None) -> LeaveRequest:
    if principal.employee_id is None:
        fail(403, "An employee profile is required.")
    replay = replay_or_create(session, actor_user_id=principal.user_id, endpoint="leave.create", key=key, payload=payload.model_dump())
    if replay:
        item = session.get(LeaveRequest, replay)
        if item: return item
    employee = session.get(Employee, principal.employee_id)
    leave_type = session.get(LeaveType, payload.leave_type_id)
    if employee is None or employee.status != "ACTIVE" or leave_type is None or not leave_type.is_active:
        fail(422, "The leave request is not eligible.")
    minutes = leave_minutes(payload.start_date, payload.end_date)
    overlap = session.scalar(select(LeaveRequest.id).where(LeaveRequest.employee_id == employee.id, LeaveRequest.status.in_(("PENDING", "APPROVED")), LeaveRequest.start_date <= payload.end_date, LeaveRequest.end_date >= payload.start_date))
    if overlap: fail(409, "The leave request overlaps an existing active request.")
    balance = session.scalar(select(LeaveBalance).where(LeaveBalance.employee_id == employee.id, LeaveBalance.leave_type_id == leave_type.id, LeaveBalance.year == payload.start_date.year))
    if balance is None or balance.allocated_minutes - balance.used_minutes - balance.pending_minutes < minutes:
        fail(409, "Insufficient available leave balance.")
    changed = session.execute(update(LeaveBalance).where(LeaveBalance.id == balance.id, LeaveBalance.version == balance.version, LeaveBalance.allocated_minutes - LeaveBalance.used_minutes - LeaveBalance.pending_minutes >= minutes).values(pending_minutes=LeaveBalance.pending_minutes + minutes, version=LeaveBalance.version + 1, updated_at=utcnow())).rowcount
    if changed != 1: fail(409, "Leave balance changed; retry the request.")
    item = LeaveRequest(employee_id=employee.id, leave_type_id=leave_type.id, start_date=payload.start_date, end_date=payload.end_date, requested_minutes=minutes, reason=payload.reason, status="PENDING")
    session.add(item); session.flush()
    manager = session.get(Employee, employee.manager_id) if employee.manager_id else None
    notify(session, manager.user_id if manager else None, "LEAVE_SUBMITTED", "Leave request submitted", "A team leave request requires review.", item.id)
    write_audit(session, action="LEAVE_REQUEST_CREATED", outcome="SUCCESS", resource_type="leave_request", actor_user_id=principal.user_id, resource_id=item.id, request_id=request_id)
    complete(session, actor_user_id=principal.user_id, endpoint="leave.create", key=key or "", reference=item.id)
    session.commit(); return item


def decide_leave(session: Session, principal: Principal, item: LeaveRequest, approve: bool, reason: str, key: str | None, request_id: str | None) -> LeaveRequest:
    endpoint = "leave.approve" if approve else "leave.reject"
    replay = replay_or_create(session, actor_user_id=principal.user_id, endpoint=endpoint, key=key, payload={"id": item.id, "reason": reason})
    if replay: return session.get(LeaveRequest, replay) or item
    if principal.employee_id is None or item.employee_id == principal.employee_id: fail(403, "You cannot decide your own leave request.")
    allowed = Permission.LEAVE_APPROVE_ANY in principal.permissions or (Permission.LEAVE_APPROVE_TEAM in principal.permissions and can_access_employee(actor_employee_id=principal.employee_id, target_employee_id=item.employee_id, allow_team=True, session=session))
    if not allowed: fail(404, "The leave request was not found.")
    if item.status != "PENDING": fail(409, "The leave request is no longer pending.")
    balance = session.scalar(select(LeaveBalance).where(LeaveBalance.employee_id == item.employee_id, LeaveBalance.leave_type_id == item.leave_type_id, LeaveBalance.year == item.start_date.year))
    if balance is None: fail(409, "Leave balance is unavailable.")
    values = {"pending_minutes": LeaveBalance.pending_minutes - item.requested_minutes, "version": LeaveBalance.version + 1, "updated_at": utcnow()}
    if approve: values["used_minutes"] = LeaveBalance.used_minutes + item.requested_minutes
    changed = session.execute(update(LeaveBalance).where(LeaveBalance.id == balance.id, LeaveBalance.version == balance.version, LeaveBalance.pending_minutes >= item.requested_minutes).values(**values)).rowcount
    changed_request = session.execute(update(LeaveRequest).where(LeaveRequest.id == item.id, LeaveRequest.version == item.version, LeaveRequest.status == "PENDING").values(status="APPROVED" if approve else "REJECTED", decision_by_employee_id=principal.employee_id, decision_reason=reason, decided_at=utcnow(), version=LeaveRequest.version + 1, updated_at=utcnow())).rowcount
    if changed != 1 or changed_request != 1: session.rollback(); fail(409, "The leave request changed; retry the decision.")
    session.refresh(item)
    target = session.get(Employee, item.employee_id)
    notify(session, target.user_id if target else None, "LEAVE_APPROVED" if approve else "LEAVE_REJECTED", "Leave request updated", "Your leave request was approved." if approve else "Your leave request was rejected.", item.id)
    write_audit(session, action="LEAVE_REQUEST_APPROVED" if approve else "LEAVE_REQUEST_REJECTED", outcome="SUCCESS", resource_type="leave_request", actor_user_id=principal.user_id, resource_id=item.id, request_id=request_id)
    complete(session, actor_user_id=principal.user_id, endpoint=endpoint, key=key or "", reference=item.id); session.commit(); return item


def cancel_leave(session: Session, principal: Principal, item: LeaveRequest, key: str | None, request_id: str | None) -> LeaveRequest:
    replay = replay_or_create(session, actor_user_id=principal.user_id, endpoint="leave.cancel", key=key, payload={"id": item.id})
    if replay: return session.get(LeaveRequest, replay) or item
    if principal.employee_id != item.employee_id: fail(404, "The leave request was not found.")
    if item.status != "PENDING": fail(409, "Only pending leave requests can be cancelled.")
    balance = session.scalar(select(LeaveBalance).where(LeaveBalance.employee_id == item.employee_id, LeaveBalance.leave_type_id == item.leave_type_id, LeaveBalance.year == item.start_date.year))
    if not balance: fail(409, "Leave balance is unavailable.")
    if session.execute(update(LeaveBalance).where(LeaveBalance.id == balance.id, LeaveBalance.version == balance.version, LeaveBalance.pending_minutes >= item.requested_minutes).values(pending_minutes=LeaveBalance.pending_minutes-item.requested_minutes, version=LeaveBalance.version+1, updated_at=utcnow())).rowcount != 1: fail(409, "Leave balance changed; retry.")
    item.status="CANCELLED"; item.cancelled_at=utcnow(); item.version += 1
    write_audit(session, action="LEAVE_REQUEST_CANCELLED", outcome="SUCCESS", resource_type="leave_request", actor_user_id=principal.user_id, resource_id=item.id, request_id=request_id)
    complete(session, actor_user_id=principal.user_id, endpoint="leave.cancel", key=key or "", reference=item.id); session.commit(); return item


def create_ticket(session: Session, principal: Principal, payload, key: str | None, request_id: str | None) -> ITTicket:
    if principal.employee_id is None: fail(403, "An employee profile is required.")
    replay = replay_or_create(session, actor_user_id=principal.user_id, endpoint="ticket.create", key=key, payload=payload.model_dump())
    if replay: return session.get(ITTicket, replay)  # type: ignore[return-value]
    employee = session.get(Employee, principal.employee_id)
    if not employee or employee.status != "ACTIVE": fail(422, "The employee is not eligible.")
    ticket = ITTicket(ticket_number=f"IT-{uuid4().hex[:12].upper()}", requester_employee_id=employee.id, department_id=employee.department_id, category=payload.category, priority=payload.priority, status="OPEN", title=payload.title.strip(), description=payload.description.strip())
    session.add(ticket); session.flush()
    notify(session, principal.user_id, "TICKET_CREATED", "IT ticket created", "Your IT ticket has been created.", ticket.id)
    write_audit(session, action="IT_TICKET_CREATED", outcome="SUCCESS", resource_type="it_ticket", actor_user_id=principal.user_id, resource_id=ticket.id, request_id=request_id)
    complete(session, actor_user_id=principal.user_id, endpoint="ticket.create", key=key or "", reference=ticket.id); session.commit(); return ticket


def assign_ticket(session: Session, principal: Principal, ticket: ITTicket, key: str | None, request_id: str | None) -> ITTicket:
    if Permission.TICKET_MANAGE_ASSIGNED not in principal.permissions or principal.employee_id is None: fail(403, "You do not have permission to assign tickets.")
    replay = replay_or_create(session, actor_user_id=principal.user_id, endpoint="ticket.assign.self", key=key, payload={"id": ticket.id})
    if replay: return session.get(ITTicket, replay) or ticket
    if ticket.assignee_employee_id is not None: fail(409, "The ticket is already assigned.")
    changed = session.execute(update(ITTicket).where(ITTicket.id == ticket.id, ITTicket.version == ticket.version, ITTicket.assignee_employee_id.is_(None)).values(assignee_employee_id=principal.employee_id, status="IN_PROGRESS", version=ITTicket.version+1, updated_at=utcnow())).rowcount
    if changed != 1: fail(409, "The ticket was assigned by another administrator.")
    session.refresh(ticket)
    requester = session.get(Employee, ticket.requester_employee_id)
    notify(session, requester.user_id if requester else None, "TICKET_UPDATED", "IT ticket assigned", "Your ticket is being worked on.", ticket.id)
    write_audit(session, action="IT_TICKET_ASSIGNED", outcome="SUCCESS", resource_type="it_ticket", actor_user_id=principal.user_id, resource_id=ticket.id, request_id=request_id)
    complete(session, actor_user_id=principal.user_id, endpoint="ticket.assign.self", key=key or "", reference=ticket.id); session.commit(); return ticket


def update_ticket(session: Session, principal: Principal, ticket: ITTicket, payload, request_id: str | None) -> ITTicket:
    if principal.employee_id != ticket.assignee_employee_id or Permission.TICKET_MANAGE_ASSIGNED not in principal.permissions: fail(404, "The ticket was not found.")
    transitions = {"OPEN": {"IN_PROGRESS"}, "IN_PROGRESS": {"RESOLVED"}, "RESOLVED": {"CLOSED"}, "CLOSED": set()}
    if payload.status not in transitions.get(ticket.status, set()): fail(409, "The ticket transition is invalid.")
    changed = session.execute(update(ITTicket).where(ITTicket.id == ticket.id, ITTicket.version == payload.version, ITTicket.assignee_employee_id == principal.employee_id).values(status=payload.status, closed_at=utcnow() if payload.status == "CLOSED" else None, version=ITTicket.version+1, updated_at=utcnow())).rowcount
    if changed != 1: fail(409, "The ticket changed; retry the update.")
    session.refresh(ticket)
    requester = session.get(Employee, ticket.requester_employee_id)
    notify(session, requester.user_id if requester else None, "TICKET_RESOLVED" if payload.status == "RESOLVED" else "TICKET_UPDATED", "IT ticket updated", f"Your IT ticket is now {payload.status}.", ticket.id)
    write_audit(session, action="IT_TICKET_RESOLVED" if payload.status == "RESOLVED" else "IT_TICKET_UPDATED", outcome="SUCCESS", resource_type="it_ticket", actor_user_id=principal.user_id, resource_id=ticket.id, request_id=request_id)
    session.commit(); return ticket
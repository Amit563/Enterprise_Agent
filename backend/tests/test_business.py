from __future__ import annotations

# ruff: noqa: E501, E701, E702, I001

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.passwords import hash_password
from app.auth.dependencies import Principal
from app.auth.tokens import create_access_token
from app.core.config import Settings
from app.main import create_app
from app.models import AuditLog, Department, Employee, EmployeeSalary, ITTicket, LeaveBalance, LeaveRequest, LeaveType, Notification, User
from app.schemas.business import LeaveRequestWrite
from app.services.business import assign_ticket, decide_leave, leave_request

PASSWORD = "Phase 5 secure synthetic password!"


@pytest.fixture
def business_client(settings: Settings) -> TestClient:
    configured = settings.model_copy(update={"auth_enabled": True, "auth_jwt_secret": "phase-five-test-secret-that-is-at-least-thirty-two-bytes"})
    with TestClient(create_app(configured)) as client:
        yield client


def person(client: TestClient, username: str, role: str, department: Department, manager: Employee | None = None) -> tuple[User, Employee]:
    with client.app.state.session_factory() as db:
        user = User(username=username, password_hash=hash_password(PASSWORD), role_code=role, is_active=True)
        db.add(user); db.flush()
        employee = Employee(user_id=user.id, employee_number=username.upper(), department_id=department.id, manager_id=manager.id if manager else None, first_name=username, last_name="Tester", email=f"{username}@example.test", job_title="Tester", status="ACTIVE", hire_date=date(2026, 1, 1))
        db.add(employee); db.commit(); return user, employee


def auth(client: TestClient, user: User) -> dict[str, str]:
    with client.app.state.session_factory() as db:
        token = create_access_token(client.app.state.settings, user_id=user.id, session_id="11111111-1111-4111-8111-111111111111", token_version=user.token_version)
        from app.models import AuthSession
        from app.auth.tokens import utcnow
        from datetime import timedelta
        db.add(AuthSession(session_id="11111111-1111-4111-8111-111111111111", family_id="22222222-2222-4222-8222-222222222222", user_id=user.id, refresh_token_hash=uuid4().hex + uuid4().hex, expires_at=utcnow()+timedelta(days=1), absolute_expires_at=utcnow()+timedelta(days=1)))
        db.commit()
    return {"Authorization": f"Bearer {token}"}


def fixture_data(client: TestClient):
    with client.app.state.session_factory() as db:
        department = Department(code="TST", name="Test Department")
        leave_type = LeaveType(code="ANNUAL", name="Annual", annual_entitlement_minutes=4800)
        db.add_all([department, leave_type]); db.commit(); return department, leave_type


def test_permission_registry_phase_five_roles() -> None:
    from app.authorization.permissions import Permission, permissions_for_role
    assert Permission.DEPARTMENT_MANAGE in permissions_for_role("HR")
    assert Permission.LEAVE_APPROVE_ANY in permissions_for_role("HR")
    assert Permission.TICKET_MANAGE_ASSIGNED in permissions_for_role("ADMIN")
    assert Permission.TICKET_MANAGE_ASSIGNED not in permissions_for_role("MANAGER")
    assert Permission.SALARY_READ_ANY not in permissions_for_role("HR")


def test_leave_reservation_idempotency_and_approval(business_client: TestClient) -> None:
    department, leave_type = fixture_data(business_client)
    manager_user, manager = person(business_client, "manager", "MANAGER", department)
    employee_user, employee = person(business_client, "employee", "EMPLOYEE", department, manager)
    with business_client.app.state.session_factory() as db:
        db.add(LeaveBalance(employee_id=employee.id, leave_type_id=leave_type.id, year=2027, allocated_minutes=960, used_minutes=0, pending_minutes=0)); db.commit()
    payload={"leave_type_id":leave_type.id,"start_date":"2027-01-05","end_date":"2027-01-05","reason":"Synthetic leave"}
    headers={**auth(business_client,employee_user),"Idempotency-Key":"leave-create-1"}
    first=business_client.post("/api/v1/leave/requests",json=payload,headers=headers); assert first.status_code==201,first.text
    second=business_client.post("/api/v1/leave/requests",json=payload,headers=headers); assert second.status_code==201 and second.json()["id"]==first.json()["id"]
    request_id=first.json()["id"]
    with business_client.app.state.session_factory() as db:
        balance=db.scalar(select(LeaveBalance)); assert balance and balance.pending_minutes==480 and balance.used_minutes==0
    decision=business_client.post(f"/api/v1/leave/requests/{request_id}/approve",json={"reason":"Approved"},headers={**auth(business_client,manager_user),"Idempotency-Key":"leave-approve-1"}); assert decision.status_code==200,decision.text
    with business_client.app.state.session_factory() as db:
        balance=db.scalar(select(LeaveBalance)); assert balance and balance.pending_minutes==0 and balance.used_minutes==480


def test_leave_denies_self_approval_and_releases_cancelled_balance(business_client: TestClient) -> None:
    department, leave_type = fixture_data(business_client)
    user, employee = person(business_client,"hr","HR",department)
    with business_client.app.state.session_factory() as db:
        db.add(LeaveBalance(employee_id=employee.id,leave_type_id=leave_type.id,year=2027,allocated_minutes=960,used_minutes=0,pending_minutes=0)); db.commit()
    headers={**auth(business_client,user),"Idempotency-Key":"self-leave"}
    created=business_client.post("/api/v1/leave/requests",json={"leave_type_id":leave_type.id,"start_date":"2027-02-01","end_date":"2027-02-01","reason":"Synthetic"},headers=headers); assert created.status_code==201
    request_id=created.json()["id"]
    assert business_client.post(f"/api/v1/leave/requests/{request_id}/approve",json={"reason":"No"},headers={**auth(business_client,user),"Idempotency-Key":"self-approve"}).status_code==403
    assert business_client.post(f"/api/v1/leave/requests/{request_id}/cancel",headers={**auth(business_client,user),"Idempotency-Key":"cancel"}).status_code==200
    with business_client.app.state.session_factory() as db:
        balance=db.scalar(select(LeaveBalance)); assert balance and balance.pending_minutes==0


def test_ticket_assignment_scope_and_minimal_queue(business_client: TestClient) -> None:
    department, _ = fixture_data(business_client)
    requester_user, _ = person(business_client,"requester","EMPLOYEE",department)
    admin_user, admin = person(business_client,"admin","ADMIN",department)
    created=business_client.post("/api/v1/tickets",json={"category":"ACCESS","priority":"HIGH","title":"Synthetic access issue","description":"Synthetic detail"},headers={**auth(business_client,requester_user),"Idempotency-Key":"ticket-1"}); assert created.status_code==201
    ticket_id=created.json()["id"]
    assert business_client.get("/api/v1/tickets/queue/unassigned",headers=auth(business_client,requester_user)).status_code==403
    queue=business_client.get("/api/v1/tickets/queue/unassigned",headers=auth(business_client,admin_user)); assert queue.status_code==200 and "description" not in queue.json()[0] and "requester_employee_id" not in queue.json()[0]
    assigned=business_client.post(f"/api/v1/tickets/{ticket_id}/assign-self",headers={**auth(business_client,admin_user),"Idempotency-Key":"assign-1"}); assert assigned.status_code==200 and assigned.json()["assignee_employee_id"]==admin.id
    assert business_client.patch(f"/api/v1/tickets/{ticket_id}",json={"status":"RESOLVED","version":assigned.json()["version"]},headers=auth(business_client,admin_user)).status_code==200


def test_employee_department_management_access_validation_and_pagination(business_client: TestClient) -> None:
    department, _ = fixture_data(business_client)
    hr_user, hr = person(business_client, "hr-manager", "HR", department)
    employee_user, employee = person(business_client, "staff-member", "EMPLOYEE", department, hr)
    outsider_user, outsider = person(business_client, "outsider", "EMPLOYEE", department)
    headers = {**auth(business_client, hr_user), "Idempotency-Key": "department-create"}
    created_department = business_client.post("/api/v1/departments", json={"code": "NEW", "name": "New Department"}, headers=headers)
    assert created_department.status_code == 201, created_department.text
    assert business_client.post("/api/v1/departments", json={"code": "NEW", "name": "New Department"}, headers=headers).json()["id"] == created_department.json()["id"]
    assert business_client.post("/api/v1/departments", json={"code": "NO", "name": "No Access"}, headers=auth(business_client, outsider_user)).status_code == 403
    payload = {"employee_number": "NEW-EMP", "department_id": created_department.json()["id"], "manager_id": hr.id, "first_name": "New", "last_name": "Employee", "email": "new.employee@example.test", "job_title": "Analyst", "hire_date": "2026-02-01"}
    created = business_client.post("/api/v1/employees", json=payload, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-create"})
    assert created.status_code == 201, created.text
    assert business_client.post("/api/v1/employees", json=payload, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-create"}).json()["id"] == created.json()["id"]
    assert business_client.post("/api/v1/employees", json={**payload, "email": "other@example.test"}, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-duplicate"}).status_code == 409
    assert business_client.post("/api/v1/employees", json={**payload, "employee_number": "BAD-DEPT", "email": "bad@example.test", "department_id": str(uuid4())}, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-invalid-dept"}).status_code == 422
    listing = business_client.get("/api/v1/employees?limit=1&offset=0&search=staff", headers=auth(business_client, hr_user))
    assert listing.status_code == 200 and listing.json()["total"] == 1 and listing.json()["items"][0]["id"] == employee.id
    assert business_client.get(f"/api/v1/employees/{employee.id}", headers=auth(business_client, employee_user)).status_code == 200
    assert business_client.get(f"/api/v1/employees/{outsider.id}", headers=auth(business_client, employee_user)).status_code == 404
    assert business_client.get(f"/api/v1/employees/{employee.id}", headers=auth(business_client, hr_user)).status_code == 200
    cycle = business_client.patch(f"/api/v1/employees/{hr.id}", json={"manager_id": employee.id, "version": 1}, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-cycle"})
    assert cycle.status_code == 409
    duplicate_edit = business_client.patch(f"/api/v1/employees/{employee.id}", json={"email": "outsider@example.test", "version": 1}, headers={**auth(business_client, hr_user), "Idempotency-Key": "employee-duplicate-edit"})
    assert duplicate_edit.status_code == 409


def test_salary_confidentiality_and_cross_user_denial_for_all_roles(business_client: TestClient) -> None:
    department, _ = fixture_data(business_client)
    users = [person(business_client, role.lower(), role, department) for role in ("EMPLOYEE", "MANAGER", "HR", "ADMIN")]
    with business_client.app.state.session_factory() as db:
        for _, employee in users:
            db.add(EmployeeSalary(employee_id=employee.id, amount_cents=123_456, currency="USD", effective_start=date(2026, 1, 1), is_current=True))
        db.commit()
    for user, employee in users:
        response = business_client.get("/api/v1/salaries/me", headers=auth(business_client, user))
        assert response.status_code == 200 and response.headers["Cache-Control"] == "no-store"
        assert response.json()["amount_cents"] == 123_456
        profile = business_client.get(f"/api/v1/employees/{employee.id}", headers=auth(business_client, user))
        assert "amount_cents" not in profile.text and "salary" not in profile.text.lower()
    for user, _ in users:
        assert business_client.get(f"/api/v1/salaries/{users[0][1].id}", headers=auth(business_client, user)).status_code == 404
    with business_client.app.state.session_factory() as db:
        assert not db.scalars(select(AuditLog).where(AuditLog.metadata_redacted.contains("123456"))).all()


def test_leave_rejection_overlap_balance_audit_notification_and_role_boundaries(business_client: TestClient) -> None:
    department, leave_type = fixture_data(business_client)
    manager_user, manager = person(business_client, "leave-manager", "MANAGER", department)
    employee_user, employee = person(business_client, "leave-employee", "EMPLOYEE", department, manager)
    hr_user, hr = person(business_client, "leave-hr", "HR", department)
    admin_user, _ = person(business_client, "leave-admin", "ADMIN", department)
    outsider_user, _ = person(business_client, "leave-outsider", "MANAGER", department)
    with business_client.app.state.session_factory() as db:
        db.add(LeaveBalance(employee_id=employee.id, leave_type_id=leave_type.id, year=2027, allocated_minutes=960, used_minutes=0, pending_minutes=0)); db.commit()
    payload = {"leave_type_id": leave_type.id, "start_date": "2027-03-01", "end_date": "2027-03-01", "reason": "Test leave"}
    created = business_client.post("/api/v1/leave/requests", json=payload, headers={**auth(business_client, employee_user), "Idempotency-Key": "leave-reject"})
    assert created.status_code == 201
    leave_id = created.json()["id"]
    assert business_client.post("/api/v1/leave/requests", json={**payload, "end_date": "2027-03-02"}, headers={**auth(business_client, employee_user), "Idempotency-Key": "leave-overlap"}).status_code == 409
    assert business_client.post("/api/v1/leave/requests", json={**payload, "start_date": "2027-03-05", "end_date": "2027-03-10"}, headers={**auth(business_client, employee_user), "Idempotency-Key": "leave-insufficient"}).status_code == 409
    assert business_client.post("/api/v1/leave/requests", json={**payload, "start_date": "2027-04-02", "end_date": "2027-04-01"}, headers={**auth(business_client, employee_user), "Idempotency-Key": "leave-dates"}).status_code == 422
    assert business_client.post(f"/api/v1/leave/requests/{leave_id}/approve", json={"reason": "No authority"}, headers={**auth(business_client, outsider_user), "Idempotency-Key": "outside-approve"}).status_code == 404
    assert business_client.post(f"/api/v1/leave/requests/{leave_id}/approve", json={"reason": "No authority"}, headers={**auth(business_client, admin_user), "Idempotency-Key": "admin-approve"}).status_code == 404
    rejected = business_client.post(f"/api/v1/leave/requests/{leave_id}/reject", json={"reason": "Rejected"}, headers={**auth(business_client, manager_user), "Idempotency-Key": "leave-reject-decision"})
    assert rejected.status_code == 200 and rejected.json()["status"] == "REJECTED"
    assert business_client.post(f"/api/v1/leave/requests/{leave_id}/approve", json={"reason": "Duplicate"}, headers={**auth(business_client, manager_user), "Idempotency-Key": "leave-after-reject"}).status_code == 409
    with business_client.app.state.session_factory() as db:
        balance = db.scalar(select(LeaveBalance)); assert balance and balance.pending_minutes == balance.used_minutes == 0
        actions = set(db.scalars(select(AuditLog.action)).all()); assert "LEAVE_REQUEST_CREATED" in actions and "LEAVE_REQUEST_REJECTED" in actions
        assert db.scalar(select(Notification).where(Notification.recipient_user_id == employee_user.id, Notification.notification_type == "LEAVE_REJECTED"))
    second = business_client.post("/api/v1/leave/requests", json={**payload, "start_date": "2027-03-04", "end_date": "2027-03-04"}, headers={**auth(business_client, employee_user), "Idempotency-Key": "leave-hr-approve"})
    assert second.status_code == 201
    assert business_client.post(f"/api/v1/leave/requests/{second.json()['id']}/approve", json={"reason": "Approved"}, headers={**auth(business_client, hr_user), "Idempotency-Key": "hr-approve"}).status_code == 200


def test_ticket_validation_idempotency_and_access_restrictions(business_client: TestClient) -> None:
    department, _ = fixture_data(business_client)
    requester_user, requester = person(business_client, "ticket-requester", "EMPLOYEE", department)
    other_user, _ = person(business_client, "ticket-other", "EMPLOYEE", department)
    admin_user, admin = person(business_client, "ticket-admin", "ADMIN", department)
    payload = {"category": "ACCESS", "priority": "HIGH", "title": "Access issue", "description": "Cannot access synthetic system"}
    first = business_client.post("/api/v1/tickets", json=payload, headers={**auth(business_client, requester_user), "Idempotency-Key": "ticket-duplicate"})
    assert first.status_code == 201
    assert business_client.post("/api/v1/tickets", json=payload, headers={**auth(business_client, requester_user), "Idempotency-Key": "ticket-duplicate"}).json()["id"] == first.json()["id"]
    assert business_client.post("/api/v1/tickets", json={**payload, "category": "INVALID"}, headers={**auth(business_client, requester_user), "Idempotency-Key": "ticket-invalid-category"}).status_code == 422
    assert business_client.post("/api/v1/tickets", json={**payload, "priority": "INVALID"}, headers={**auth(business_client, requester_user), "Idempotency-Key": "ticket-invalid-priority"}).status_code == 422
    assert business_client.get(f"/api/v1/tickets/{first.json()['id']}", headers=auth(business_client, other_user)).status_code == 404
    assert business_client.post(f"/api/v1/tickets/{first.json()['id']}/assign-self", headers={**auth(business_client, requester_user), "Idempotency-Key": "employee-assign"}).status_code == 403
    assigned = business_client.post(f"/api/v1/tickets/{first.json()['id']}/assign-self", headers={**auth(business_client, admin_user), "Idempotency-Key": "admin-assign"})
    assert assigned.status_code == 200 and assigned.json()["assignee_employee_id"] == admin.id
    assert business_client.get(f"/api/v1/tickets/{first.json()['id']}", headers=auth(business_client, admin_user)).status_code == 200
    assert business_client.patch(f"/api/v1/tickets/{first.json()['id']}", json={"status": "RESOLVED", "version": assigned.json()["version"]}, headers=auth(business_client, requester_user)).status_code == 404


def test_idempotency_key_conflict_does_not_create_second_ticket(business_client: TestClient) -> None:
    department, _ = fixture_data(business_client)
    user, employee = person(business_client, "idempotency-user", "EMPLOYEE", department)
    headers = {**auth(business_client, user), "Idempotency-Key": "conflicting-key"}
    first = business_client.post("/api/v1/tickets", json={"category": "ACCESS", "priority": "LOW", "title": "First ticket", "description": "First description"}, headers=headers)
    assert first.status_code == 201
    second = business_client.post("/api/v1/tickets", json={"category": "ACCESS", "priority": "LOW", "title": "Second ticket", "description": "Second description"}, headers=headers)
    assert second.status_code == 409
    with business_client.app.state.session_factory() as db:
        assert len(db.scalars(select(ITTicket).where(ITTicket.requester_employee_id == employee.id)).all()) == 1


def test_independent_session_concurrency_preserves_leave_and_ticket_invariants(business_client: TestClient) -> None:
    department, leave_type = fixture_data(business_client)
    employee_user, employee = person(business_client, "concurrent-employee", "EMPLOYEE", department)
    admin_one_user, admin_one = person(business_client, "concurrent-admin-one", "ADMIN", department)
    admin_two_user, admin_two = person(business_client, "concurrent-admin-two", "ADMIN", department)
    with business_client.app.state.session_factory() as db:
        db.add(LeaveBalance(employee_id=employee.id, leave_type_id=leave_type.id, year=2027, allocated_minutes=480, used_minutes=0, pending_minutes=0))
        ticket = ITTicket(ticket_number="IT-CONCURRENT", requester_employee_id=employee.id, department_id=department.id, category="ACCESS", priority="LOW", status="OPEN", title="Concurrent ticket", description="Concurrent assignment test")
        db.add(ticket); db.commit(); ticket_id = ticket.id
    employee_principal = Principal(user_id=employee_user.id, employee_id=employee.id, session_id="concurrency-employee", role_code="EMPLOYEE", token_version=1)
    admin_principals = [Principal(user_id=admin_one_user.id, employee_id=admin_one.id, session_id="concurrency-admin-one", role_code="ADMIN", token_version=1), Principal(user_id=admin_two_user.id, employee_id=admin_two.id, session_id="concurrency-admin-two", role_code="ADMIN", token_version=1)]
    def submit(key: str) -> str:
        with business_client.app.state.session_factory() as db:
            try:
                item = leave_request(db, employee_principal, LeaveRequestWrite(leave_type_id=leave_type.id, start_date=date(2027, 5, 1), end_date=date(2027, 5, 1), reason="Concurrency"), key, None)
                return item.id
            except Exception as error:
                return type(error).__name__
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(submit, ["concurrent-leave-one", "concurrent-leave-two"]))
    with business_client.app.state.session_factory() as db:
        balance = db.scalar(select(LeaveBalance).where(LeaveBalance.employee_id == employee.id)); assert balance and 0 <= balance.pending_minutes <= balance.allocated_minutes
        assert len(db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id == employee.id)).all()) == 1
    def assign(principal: Principal, key: str) -> str:
        with business_client.app.state.session_factory() as db:
            try:
                return assign_ticket(db, principal, db.get(ITTicket, ticket_id), key, None).assignee_employee_id or ""
            except Exception as error:
                return type(error).__name__
    with ThreadPoolExecutor(max_workers=2) as pool:
        assignments = list(pool.map(lambda value: assign(*value), zip(admin_principals, ["assign-one", "assign-two"], strict=True)))
    with business_client.app.state.session_factory() as db:
        ticket = db.get(ITTicket, ticket_id); assert ticket and ticket.assignee_employee_id in {admin_one.id, admin_two.id}
        assert sum(value in {admin_one.id, admin_two.id} for value in assignments) == 1


def test_independent_session_concurrent_leave_approval_deducts_once(business_client: TestClient) -> None:
    department, leave_type = fixture_data(business_client)
    manager_user, manager = person(business_client, "approval-manager", "MANAGER", department)
    employee_user, employee = person(business_client, "approval-employee", "EMPLOYEE", department, manager)
    with business_client.app.state.session_factory() as db:
        db.add(LeaveBalance(employee_id=employee.id, leave_type_id=leave_type.id, year=2027, allocated_minutes=480, used_minutes=0, pending_minutes=480))
        request = LeaveRequest(employee_id=employee.id, leave_type_id=leave_type.id, start_date=date(2027, 6, 1), end_date=date(2027, 6, 1), requested_minutes=480, reason="Concurrent approval", status="PENDING")
        db.add(request); db.commit(); leave_id = request.id
    principal = Principal(user_id=manager_user.id, employee_id=manager.id, session_id="concurrency-approval", role_code="MANAGER", token_version=1)
    def approve(key: str) -> str:
        with business_client.app.state.session_factory() as db:
            try:
                item = db.get(LeaveRequest, leave_id)
                assert item is not None
                return decide_leave(db, principal, item, True, "Approved", key, None).status
            except Exception as error:
                return type(error).__name__
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(approve, ["approval-one", "approval-two"]))
    with business_client.app.state.session_factory() as db:
        balance = db.scalar(select(LeaveBalance).where(LeaveBalance.employee_id == employee.id))
        request = db.get(LeaveRequest, leave_id)
        assert balance and balance.pending_minutes == 0 and balance.used_minutes == 480
        assert request and request.status == "APPROVED"
        assert outcomes.count("APPROVED") == 1

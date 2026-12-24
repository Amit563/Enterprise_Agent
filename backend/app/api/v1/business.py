from __future__ import annotations

# ruff: noqa: E501, E701, E702, F401, F403, F405, I001

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import Principal, get_current_user, require_permission
from app.auth.service import change_role, deactivate_user, revoke_user_sessions
from app.authorization.permissions import Permission
from app.authorization.policies import can_access_employee
from app.db.session import get_db_session
from app.models import AuditLog, Department, Employee, EmployeeSalary, ITTicket, LeaveBalance, LeaveRequest, LeaveType, Notification, User
from app.schemas.business import *
from app.services.audit import write_audit
from app.services.business import assign_ticket, assert_employee_access, assert_no_cycle, cancel_leave, create_ticket, decide_leave, fail, leave_request, page, update_ticket
from app.services.idempotency import IdempotencyConflict

router = APIRouter(tags=["business"])
Db = Annotated[Session, Depends(get_db_session)]
Current = Annotated[Principal, Depends(get_current_user)]


def request_id(request: Request) -> str | None: return getattr(request.state, "request_id", None)
def dept_out(item: Department) -> DepartmentOut: return DepartmentOut(id=item.id, code=item.code, name=item.name, is_active=item.is_active, manager_employee_id=item.manager_employee_id)
def employee_out(item: Employee) -> EmployeeOut: return EmployeeOut(id=item.id, employee_number=item.employee_number, first_name=item.first_name, last_name=item.last_name, email=item.email, job_title=item.job_title, status=item.status, hire_date=item.hire_date, department=dept_out(item.department), manager_employee_id=item.manager_id, version=item.version)
def leave_out(item: LeaveRequest) -> LeaveRequestOut: return LeaveRequestOut(id=item.id, employee_id=item.employee_id, leave_type_id=item.leave_type_id, start_date=item.start_date, end_date=item.end_date, requested_minutes=item.requested_minutes, reason=item.reason, status=item.status, decision_reason=item.decision_reason, decision_by_employee_id=item.decision_by_employee_id, version=item.version)
def ticket_out(item: ITTicket) -> TicketOut: return TicketOut(id=item.id, ticket_number=item.ticket_number, requester_employee_id=item.requester_employee_id, assignee_employee_id=item.assignee_employee_id, category=item.category, priority=item.priority, status=item.status, title=item.title, description=item.description, version=item.version, created_at=item.created_at, closed_at=item.closed_at)

@router.get("/departments", response_model=DepartmentPageOut)
def departments(db: Db, _: Current, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0), active: bool | None = None) -> DepartmentPageOut:
    query = select(Department)
    if active is not None:
        query = query.where(Department.is_active == active)
    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    return DepartmentPageOut(items=[dept_out(x) for x in db.scalars(query.order_by(Department.code).limit(limit).offset(offset)).all()], limit=limit, offset=offset, total=total)

@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(payload: DepartmentWrite, request: Request, db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.DEPARTMENT_MANAGE))], idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")]=None) -> DepartmentOut:
    from app.services.idempotency import complete, replay_or_create
    replay = replay_or_create(db, actor_user_id=principal.user_id, endpoint="department.create", key=idempotency_key, payload=payload.model_dump())
    if replay:
        item = db.get(Department, replay)
        if item: return dept_out(item)
    if payload.manager_employee_id and not db.get(Employee, payload.manager_employee_id): fail(422, "Department manager does not exist.")
    item=Department(**payload.model_dump()); db.add(item)
    try: db.flush()
    except IntegrityError as error: db.rollback(); raise HTTPException(409, "Department code or name already exists.") from error
    write_audit(db, action="DEPARTMENT_CREATED", outcome="SUCCESS", resource_type="department", actor_user_id=principal.user_id, resource_id=item.id, request_id=request_id(request)); complete(db, actor_user_id=principal.user_id, endpoint="department.create", key=idempotency_key or "", reference=item.id); db.commit(); return dept_out(item)

@router.patch("/departments/{department_id}", response_model=DepartmentOut)
def patch_department(department_id: str, payload: DepartmentPatch, request: Request, db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.DEPARTMENT_MANAGE))], idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")]=None) -> DepartmentOut:
    from app.services.idempotency import complete, replay_or_create
    replay = replay_or_create(db, actor_user_id=principal.user_id, endpoint="department.patch", key=idempotency_key, payload={"id": department_id, **payload.model_dump(exclude_unset=True)})
    if replay:
        item = db.get(Department, replay)
        if item: return dept_out(item)
    item=db.get(Department, department_id)
    if not item: fail(404, "The requested department was not found.")
    values=payload.model_dump(exclude_unset=True)
    if "manager_employee_id" in values and values["manager_employee_id"] and not db.get(Employee, values["manager_employee_id"]): fail(422, "Department manager does not exist.")
    for key,value in values.items(): setattr(item,key,value)
    write_audit(db, action="DEPARTMENT_UPDATED", outcome="SUCCESS", resource_type="department", actor_user_id=principal.user_id, resource_id=item.id, request_id=request_id(request)); complete(db, actor_user_id=principal.user_id, endpoint="department.patch", key=idempotency_key or "", reference=item.id)
    try: db.commit()
    except IntegrityError as error: db.rollback(); raise HTTPException(409, "Department code or name already exists.") from error
    return dept_out(item)

@router.get("/employees/me", response_model=EmployeeOut)
def me_employee(db: Db, principal: Current) -> EmployeeOut:
    item=db.scalar(select(Employee).options(joinedload(Employee.department)).where(Employee.id==principal.employee_id))
    if not item: fail(404, "Employee profile not found.")
    return employee_out(item)

@router.get("/employees", response_model=EmployeePageOut)
def employees(db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.EMPLOYEE_MANAGE))], limit: int=Query(20,ge=1,le=100), offset: int=Query(0,ge=0), department_id: str | None = None, status_filter: str | None = Query(None, alias="status"), search: str | None = Query(None, min_length=1, max_length=100)) -> EmployeePageOut:
    query = select(Employee).options(joinedload(Employee.department))
    if department_id:
        query = query.where(Employee.department_id == department_id)
    if status_filter:
        query = query.where(Employee.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(Employee.employee_number.like(pattern) | Employee.first_name.like(pattern) | Employee.last_name.like(pattern) | Employee.email.like(pattern))
    total = int(db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0)
    return EmployeePageOut(items=[employee_out(x) for x in db.scalars(query.order_by(Employee.employee_number).limit(limit).offset(offset)).all()], limit=limit, offset=offset, total=total)

@router.get("/employees/me/team", response_model=list[EmployeeOut])
def team(db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.PROFILE_READ_TEAM))]) -> list[EmployeeOut]:
    return [employee_out(x) for x in db.scalars(select(Employee).options(joinedload(Employee.department)).where(Employee.manager_id==principal.employee_id, Employee.status=="ACTIVE")).all()]

@router.get("/employees/{employee_id}", response_model=EmployeeOut)
def employee(employee_id: str, db: Db, principal: Current) -> EmployeeOut:
    assert_employee_access(db, principal, employee_id); item=db.scalar(select(Employee).options(joinedload(Employee.department)).where(Employee.id==employee_id))
    if not item: fail(404,"The requested employee was not found.")
    return employee_out(item)

@router.post("/employees", response_model=EmployeeOut, status_code=201)
def create_employee(payload: EmployeeWrite, request: Request, db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.EMPLOYEE_MANAGE))], idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")]=None) -> EmployeeOut:
    from app.services.idempotency import complete, replay_or_create
    replay = replay_or_create(db, actor_user_id=principal.user_id, endpoint="employee.create", key=idempotency_key, payload=payload.model_dump())
    if replay:
        item = db.scalar(select(Employee).options(joinedload(Employee.department)).where(Employee.id == replay))
        if item: return employee_out(item)
    if not db.get(Department,payload.department_id): fail(422,"Department does not exist.")
    if payload.manager_id and not db.get(Employee,payload.manager_id): fail(422,"Manager does not exist.")
    item=Employee(**payload.model_dump()); db.add(item)
    try: db.flush()
    except IntegrityError as error: db.rollback(); raise HTTPException(409,"Employee number or email already exists.") from error
    write_audit(db,action="EMPLOYEE_CREATED",outcome="SUCCESS",resource_type="employee",actor_user_id=principal.user_id,resource_id=item.id,request_id=request_id(request)); complete(db, actor_user_id=principal.user_id, endpoint="employee.create", key=idempotency_key or "", reference=item.id); db.commit(); db.refresh(item); db.refresh(item, ["department"]); return employee_out(item)

@router.patch("/employees/{employee_id}", response_model=EmployeeOut)
def patch_employee(employee_id: str,payload: EmployeePatch,request: Request,db: Db,principal: Annotated[Principal, Depends(require_permission(Permission.EMPLOYEE_MANAGE))],idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")]=None) -> EmployeeOut:
    from app.services.idempotency import complete, replay_or_create
    replay = replay_or_create(db, actor_user_id=principal.user_id, endpoint="employee.patch", key=idempotency_key, payload={"id": employee_id, **payload.model_dump(exclude_unset=True)})
    if replay:
        item = db.scalar(select(Employee).options(joinedload(Employee.department)).where(Employee.id == replay))
        if item: return employee_out(item)
    item=db.get(Employee,employee_id)
    if not item: fail(404,"The requested employee was not found.")
    if item.version != payload.version: fail(409,"Employee record changed; refresh and retry.")
    values=payload.model_dump(exclude_unset=True,exclude={"version"})
    if values.get("department_id") and not db.get(Department,values["department_id"]): fail(422,"Department does not exist.")
    if "manager_id" in values:
        if values["manager_id"] and not db.get(Employee,values["manager_id"]): fail(422,"Manager does not exist.")
        assert_no_cycle(db,item.id,values["manager_id"])
    for key,value in values.items(): setattr(item,key,value)
    item.version+=1; write_audit(db,action="EMPLOYEE_UPDATED",outcome="SUCCESS",resource_type="employee",actor_user_id=principal.user_id,resource_id=item.id,request_id=request_id(request)); complete(db, actor_user_id=principal.user_id, endpoint="employee.patch", key=idempotency_key or "", reference=item.id)
    try: db.commit()
    except IntegrityError as error: db.rollback(); raise HTTPException(409,"Employee number or email already exists.") from error
    db.refresh(item); db.refresh(item,["department"]); return employee_out(item)

@router.get("/salaries/me", response_model=SalaryOut)
def salary(db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.SALARY_READ_SELF))], response: Response) -> SalaryOut:
    response.headers["Cache-Control"]="no-store"
    item=db.scalar(select(EmployeeSalary).where(EmployeeSalary.employee_id==principal.employee_id,EmployeeSalary.is_current.is_(True)).order_by(EmployeeSalary.effective_start.desc()))
    if not item: fail(404,"Salary information was not found.")
    return SalaryOut(amount_cents=item.amount_cents,currency=item.currency,effective_start=item.effective_start,effective_end=item.effective_end)

@router.get("/leave/types", response_model=list[LeaveTypeOut])
def leave_types(db: Db, _: Current) -> list[LeaveTypeOut]:
    return [LeaveTypeOut(id=x.id,code=x.code,name=x.name,annual_entitlement_minutes=x.annual_entitlement_minutes) for x in db.scalars(select(LeaveType).where(LeaveType.is_active.is_(True)).order_by(LeaveType.code)).all()]

@router.get("/leave/balances/me", response_model=list[LeaveBalanceOut])
def balances(db: Db, principal: Current) -> list[LeaveBalanceOut]:
    rows=db.execute(select(LeaveBalance,LeaveType).join(LeaveType).where(LeaveBalance.employee_id==principal.employee_id).order_by(LeaveBalance.year.desc(),LeaveType.code)).all()
    return [LeaveBalanceOut(leave_type=LeaveTypeOut(id=t.id,code=t.code,name=t.name,annual_entitlement_minutes=t.annual_entitlement_minutes),year=b.year,allocated_minutes=b.allocated_minutes,used_minutes=b.used_minutes,pending_minutes=b.pending_minutes,available_minutes=b.allocated_minutes-b.used_minutes-b.pending_minutes,version=b.version) for b,t in rows]

@router.get("/leave/requests/me", response_model=list[LeaveRequestOut])
def my_leaves(db: Db, principal: Current) -> list[LeaveRequestOut]: return [leave_out(x) for x in db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id==principal.employee_id).order_by(LeaveRequest.submitted_at.desc())).all()]

@router.post("/leave/requests", response_model=LeaveRequestOut, status_code=201)
def create_leave(payload: LeaveRequestWrite, request: Request, db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.LEAVE_APPLY_SELF))], idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")]=None) -> LeaveRequestOut:
    try: return leave_out(leave_request(db,principal,payload,idempotency_key,request_id(request)))
    except IdempotencyConflict as error: raise HTTPException(409,str(error)) from error

@router.get("/leave/requests/team", response_model=list[LeaveRequestOut])
def team_leaves(db: Db, principal: Annotated[Principal, Depends(require_permission(Permission.LEAVE_READ_TEAM))]) -> list[LeaveRequestOut]:
    if Permission.LEAVE_APPROVE_ANY in principal.permissions: rows=db.scalars(select(LeaveRequest).where(LeaveRequest.status=="PENDING").order_by(LeaveRequest.submitted_at)).all()
    else: rows=[x for x in db.scalars(select(LeaveRequest).where(LeaveRequest.status=="PENDING")).all() if can_access_employee(actor_employee_id=principal.employee_id,target_employee_id=x.employee_id,allow_team=True,session=db)]
    return [leave_out(x) for x in rows]

@router.get("/leave/requests/{leave_id}", response_model=LeaveRequestOut)
def get_leave(leave_id: str, db: Db, principal: Current) -> LeaveRequestOut:
    item=db.get(LeaveRequest,leave_id)
    if not item: fail(404,"The leave request was not found.")
    if item.employee_id!=principal.employee_id and not (Permission.LEAVE_APPROVE_ANY in principal.permissions or (Permission.LEAVE_READ_TEAM in principal.permissions and can_access_employee(actor_employee_id=principal.employee_id,target_employee_id=item.employee_id,allow_team=True,session=db))): fail(404,"The leave request was not found.")
    return leave_out(item)

@router.post("/leave/requests/{leave_id}/cancel", response_model=LeaveRequestOut)
def cancel(leave_id: str,request: Request,db: Db,principal: Current,idempotency_key: Annotated[str | None,Header(alias="Idempotency-Key")]=None) -> LeaveRequestOut:
    item=db.get(LeaveRequest,leave_id)
    if not item: fail(404,"The leave request was not found.")
    try:return leave_out(cancel_leave(db,principal,item,idempotency_key,request_id(request)))
    except IdempotencyConflict as error:raise HTTPException(409,str(error)) from error

@router.post("/leave/requests/{leave_id}/approve", response_model=LeaveRequestOut)
def approve(leave_id: str,payload: LeaveDecisionWrite,request: Request,db: Db,principal: Current,idempotency_key: Annotated[str | None,Header(alias="Idempotency-Key")]=None) -> LeaveRequestOut:
    item=db.get(LeaveRequest,leave_id)
    if not item: fail(404,"The leave request was not found.")
    try:return leave_out(decide_leave(db,principal,item,True,payload.reason,idempotency_key,request_id(request)))
    except IdempotencyConflict as error:raise HTTPException(409,str(error)) from error

@router.post("/leave/requests/{leave_id}/reject", response_model=LeaveRequestOut)
def reject(leave_id: str,payload: LeaveDecisionWrite,request: Request,db: Db,principal: Current,idempotency_key: Annotated[str | None,Header(alias="Idempotency-Key")]=None) -> LeaveRequestOut:
    item=db.get(LeaveRequest,leave_id)
    if not item: fail(404,"The leave request was not found.")
    try:return leave_out(decide_leave(db,principal,item,False,payload.reason,idempotency_key,request_id(request)))
    except IdempotencyConflict as error:raise HTTPException(409,str(error)) from error

@router.get("/tickets/me", response_model=list[TicketOut])
def my_tickets(db: Db, principal: Current) -> list[TicketOut]: return [ticket_out(x) for x in db.scalars(select(ITTicket).where(ITTicket.requester_employee_id==principal.employee_id).order_by(ITTicket.created_at.desc())).all()]

@router.post("/tickets", response_model=TicketOut, status_code=201)
def new_ticket(payload: TicketWrite,request: Request,db: Db,principal: Annotated[Principal,Depends(require_permission(Permission.TICKET_CREATE_SELF))],idempotency_key: Annotated[str | None,Header(alias="Idempotency-Key")]=None) -> TicketOut:
    try:return ticket_out(create_ticket(db,principal,payload,idempotency_key,request_id(request)))
    except IdempotencyConflict as error:raise HTTPException(409,str(error)) from error

@router.get("/tickets/queue/unassigned", response_model=list[TicketQueueOut])
def unassigned_tickets(db: Db, principal: Annotated[Principal,Depends(require_permission(Permission.TICKET_MANAGE_ASSIGNED))]) -> list[TicketQueueOut]:
    return [TicketQueueOut(id=x.id,ticket_number=x.ticket_number,category=x.category,priority=x.priority,title=x.title,created_at=x.created_at) for x in db.scalars(select(ITTicket).where(ITTicket.assignee_employee_id.is_(None),ITTicket.status=="OPEN").order_by(ITTicket.created_at).limit(100)).all()]

@router.post("/tickets/{ticket_id}/assign-self", response_model=TicketOut)
def ticket_assign(ticket_id: str,request: Request,db: Db,principal: Annotated[Principal,Depends(require_permission(Permission.TICKET_MANAGE_ASSIGNED))],idempotency_key: Annotated[str | None,Header(alias="Idempotency-Key")]=None) -> TicketOut:
    item=db.get(ITTicket,ticket_id)
    if not item: fail(404,"The ticket was not found.")
    try:return ticket_out(assign_ticket(db,principal,item,idempotency_key,request_id(request)))
    except IdempotencyConflict as error:raise HTTPException(409,str(error)) from error

@router.get("/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: str,db: Db,principal: Current) -> TicketOut:
    item=db.get(ITTicket,ticket_id)
    if not item or (item.requester_employee_id!=principal.employee_id and item.assignee_employee_id!=principal.employee_id): fail(404,"The ticket was not found.")
    return ticket_out(item)

@router.patch("/tickets/{ticket_id}", response_model=TicketOut)
def patch_ticket(ticket_id: str,payload: TicketPatch,request: Request,db: Db,principal: Current) -> TicketOut:
    item=db.get(ITTicket,ticket_id)
    if not item: fail(404,"The ticket was not found.")
    return ticket_out(update_ticket(db,principal,item,payload,request_id(request)))

@router.get("/notifications/me", response_model=list[NotificationOut])
def notifications(db: Db, principal: Current) -> list[NotificationOut]:
    return [NotificationOut(id=x.id,notification_type=x.notification_type,title=x.title,body=x.body,source=x.source,read_at=x.read_at,created_at=x.created_at) for x in db.scalars(select(Notification).where(Notification.recipient_user_id==principal.user_id).order_by(Notification.created_at.desc()).limit(100)).all()]

@router.get("/notifications/me/unread-count")
def unread_notifications(db: Db, principal: Current) -> dict[str,int]: return {"count":int(db.scalar(select(func.count()).select_from(Notification).where(Notification.recipient_user_id==principal.user_id,Notification.read_at.is_(None))) or 0)}

@router.post("/notifications/{notification_id}/read", status_code=204)
def read_notification(notification_id: str,request: Request,db: Db,principal: Current) -> Response:
    item=db.get(Notification,notification_id)
    if not item or item.recipient_user_id!=principal.user_id: fail(404,"The notification was not found.")
    if item.read_at is None:
        from app.auth.tokens import utcnow
        item.read_at=utcnow(); write_audit(db,action="NOTIFICATION_READ",outcome="SUCCESS",resource_type="notification",actor_user_id=principal.user_id,resource_id=item.id,request_id=request_id(request)); db.commit()
    return Response(status_code=204)

@router.post("/notifications/me/read-all", status_code=204)
def read_all_notifications(db: Db, principal: Current) -> Response:
    from app.auth.tokens import utcnow
    db.query(Notification).filter(Notification.recipient_user_id==principal.user_id,Notification.read_at.is_(None)).update({Notification.read_at:utcnow()},synchronize_session=False); db.commit(); return Response(status_code=204)

@router.get("/admin/users", response_model=list[UserOut])
def users(db: Db, _: Annotated[Principal,Depends(require_permission(Permission.USER_MANAGE))], role: str|None=None, active: bool|None=None, limit: int=Query(20,ge=1,le=100),offset: int=Query(0,ge=0)) -> list[UserOut]:
    query=select(User)
    if role: query=query.where(User.role_code==role)
    if active is not None: query=query.where(User.is_active==active)
    return [UserOut(id=x.id,username=x.username,role_code=x.role_code,is_active=x.is_active,employee_id=x.employee.id if x.employee else None) for x in page(db, query.order_by(User.username),limit,offset)]

@router.post("/admin/users/{user_id}/role", response_model=UserOut)
def user_role(user_id: str,payload: RoleWrite,request: Request,db: Db,principal: Annotated[Principal,Depends(require_permission(Permission.ROLE_ASSIGN))]) -> UserOut:
    if user_id==principal.user_id: fail(403,"You cannot change your own role.")
    item=db.get(User,user_id)
    if not item: fail(404,"The user was not found.")
    try: change_role(db,user=item,role_code=payload.role_code,request_id=request_id(request))
    except ValueError as error: raise HTTPException(409,str(error)) from error
    return UserOut(id=item.id,username=item.username,role_code=item.role_code,is_active=item.is_active,employee_id=item.employee.id if item.employee else None)

@router.post("/admin/users/{user_id}/deactivate", status_code=204)
def user_deactivate(user_id: str,request: Request,db: Db,principal: Annotated[Principal,Depends(require_permission(Permission.USER_DEACTIVATE))]) -> Response:
    if user_id==principal.user_id: fail(403,"You cannot deactivate your own account.")
    item=db.get(User,user_id)
    if not item: fail(404,"The user was not found.")
    try: deactivate_user(db,user=item,request_id=request_id(request))
    except ValueError as error: raise HTTPException(409,str(error)) from error
    return Response(status_code=204)

@router.post("/admin/users/{user_id}/revoke-sessions", status_code=204)
def user_revoke_sessions(user_id: str,request: Request,db: Db,principal: Annotated[Principal,Depends(require_permission(Permission.USER_MANAGE))]) -> Response:
    item=db.get(User,user_id)
    if not item: fail(404,"The user was not found.")
    revoke_user_sessions(db,item.id); write_audit(db,action="AUTH_SESSIONS_REVOKED",outcome="SUCCESS",resource_type="user",actor_user_id=principal.user_id,resource_id=item.id,request_id=request_id(request)); db.commit(); return Response(status_code=204)

@router.get("/audit-logs", response_model=list[AuditOut])
def audit_logs(db: Db, _: Annotated[Principal,Depends(require_permission(Permission.AUDIT_READ))], action: str|None=None, outcome: str|None=None, request_id_filter: str|None=Query(None,alias="request_id"), limit: int=Query(20,ge=1,le=100),offset: int=Query(0,ge=0)) -> list[AuditOut]:
    query=select(AuditLog)
    if action: query=query.where(AuditLog.action==action)
    if outcome: query=query.where(AuditLog.outcome==outcome)
    if request_id_filter: query=query.where(AuditLog.request_id==request_id_filter)
    return [AuditOut(id=x.id,action=x.action,resource_type=x.resource_type,resource_id=x.resource_id,outcome=x.outcome,request_id=x.request_id,created_at=x.created_at) for x in page(db, query.order_by(AuditLog.created_at.desc()),limit,offset)]

@router.get("/dashboard/summary")
def dashboard(db: Db, principal: Current) -> dict[str,int]:
    result={"unread_notifications":int(db.scalar(select(func.count()).select_from(Notification).where(Notification.recipient_user_id==principal.user_id,Notification.read_at.is_(None))) or 0)}
    if principal.employee_id:
        result.update({"pending_leave_requests":int(db.scalar(select(func.count()).select_from(LeaveRequest).where(LeaveRequest.employee_id==principal.employee_id,LeaveRequest.status=="PENDING")) or 0),"open_tickets":int(db.scalar(select(func.count()).select_from(ITTicket).where(ITTicket.requester_employee_id==principal.employee_id,ITTicket.status.in_(("OPEN","IN_PROGRESS")))) or 0)})
    if Permission.PROFILE_READ_TEAM in principal.permissions: result["team_count"]=int(db.scalar(select(func.count()).select_from(Employee).where(Employee.manager_id==principal.employee_id,Employee.status=="ACTIVE")) or 0)
    if Permission.EMPLOYEE_MANAGE in principal.permissions: result["employee_count"]=int(db.scalar(select(func.count()).select_from(Employee)) or 0)
    if Permission.USER_MANAGE in principal.permissions: result["user_count"]=int(db.scalar(select(func.count()).select_from(User)) or 0)
    return result
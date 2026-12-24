from __future__ import annotations

from enum import StrEnum


class Permission(StrEnum):
    AI_CHAT_USE = "ai.chat.use"
    PROFILE_READ_SELF = "employee.read.self"
    PROFILE_READ_TEAM = "employee.read.team"
    EMPLOYEE_MANAGE = "employee.manage"
    DEPARTMENT_MANAGE = "department.manage"
    SALARY_READ_SELF = "salary.read.self"
    SALARY_READ_ANY = "salary.read.any"
    LEAVE_READ_SELF = "leave.read.self"
    LEAVE_APPLY_SELF = "leave.apply.self"
    LEAVE_READ_TEAM = "leave.read.team"
    LEAVE_APPROVE_TEAM = "leave.approve.team"
    LEAVE_APPROVE_ANY = "leave.approve.any"
    TICKET_CREATE_SELF = "ticket.create.self"
    TICKET_READ_SELF = "ticket.read.self"
    TICKET_MANAGE_ASSIGNED = "ticket.manage.assigned"
    NOTIFICATION_READ_SELF = "notification.read.self"
    DOCUMENT_READ_AUTHORIZED = "document.read.authorized"
    DOCUMENT_MANAGE_AUTHORIZED = "document.manage.authorized"
    USER_ACTIVATE = "admin.users.activate"
    USER_DEACTIVATE = "admin.users.deactivate"
    USER_MANAGE = "admin.users.manage"
    ROLE_ASSIGN = "admin.roles.assign"
    AUDIT_READ = "audit.read"


REGISTRY_VERSION = "1.2"
ROLE_PERMISSIONS: dict[str, frozenset[Permission]] = {
    "EMPLOYEE": frozenset(
        {
            Permission.AI_CHAT_USE,
            Permission.PROFILE_READ_SELF,
            Permission.SALARY_READ_SELF,
            Permission.LEAVE_READ_SELF,
            Permission.LEAVE_APPLY_SELF,
            Permission.TICKET_CREATE_SELF,
            Permission.TICKET_READ_SELF,
            Permission.NOTIFICATION_READ_SELF,
            Permission.DOCUMENT_READ_AUTHORIZED,
        }
    ),
    "MANAGER": frozenset(
        {
            Permission.AI_CHAT_USE,
            Permission.PROFILE_READ_SELF,
            Permission.SALARY_READ_SELF,
            Permission.LEAVE_READ_SELF,
            Permission.LEAVE_APPLY_SELF,
            Permission.TICKET_CREATE_SELF,
            Permission.TICKET_READ_SELF,
            Permission.NOTIFICATION_READ_SELF,
            Permission.DOCUMENT_READ_AUTHORIZED,
            Permission.PROFILE_READ_TEAM,
            Permission.LEAVE_READ_TEAM,
            Permission.LEAVE_APPROVE_TEAM,
        }
    ),
    "HR": frozenset(
        {
            Permission.AI_CHAT_USE,
            Permission.PROFILE_READ_SELF,
            Permission.SALARY_READ_SELF,
            Permission.LEAVE_READ_SELF,
            Permission.LEAVE_APPLY_SELF,
            Permission.TICKET_CREATE_SELF,
            Permission.TICKET_READ_SELF,
            Permission.NOTIFICATION_READ_SELF,
            Permission.DOCUMENT_READ_AUTHORIZED,
            Permission.EMPLOYEE_MANAGE,
            Permission.DEPARTMENT_MANAGE,
            Permission.LEAVE_READ_TEAM,
            Permission.LEAVE_APPROVE_ANY,
        }
    ),
    "ADMIN": frozenset(
        {
            Permission.AI_CHAT_USE,
            Permission.PROFILE_READ_SELF,
            Permission.SALARY_READ_SELF,
            Permission.LEAVE_READ_SELF,
            Permission.LEAVE_APPLY_SELF,
            Permission.TICKET_CREATE_SELF,
            Permission.TICKET_READ_SELF,
            Permission.NOTIFICATION_READ_SELF,
            Permission.DOCUMENT_READ_AUTHORIZED,
            Permission.USER_ACTIVATE,
            Permission.USER_DEACTIVATE,
            Permission.USER_MANAGE,
            Permission.ROLE_ASSIGN,
            Permission.AUDIT_READ,
            Permission.TICKET_MANAGE_ASSIGNED,
        }
    ),
}


def permissions_for_role(role_code: str) -> frozenset[Permission]:
    return ROLE_PERMISSIONS.get(role_code, frozenset())

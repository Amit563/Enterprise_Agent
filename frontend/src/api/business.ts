import { fetchJson } from "./client";

export type User = { id: string; username: string; role_code: string; is_active: boolean };
export type Employee = {
  id: string;
  employee_number: string;
  first_name: string;
  last_name: string;
  email: string;
  job_title: string;
  status: string;
  hire_date: string;
  manager_employee_id: string | null;
  department: { id: string; code: string; name: string };
  version: number;
};
export type Department = {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
  manager_employee_id: string | null;
};
export type PageResult<T> = { items: T[]; limit: number; offset: number; total: number };
export type LeaveType = {
  id: string;
  code: string;
  name: string;
  annual_entitlement_minutes: number;
};
export type LeaveBalance = {
  year: number;
  allocated_minutes: number;
  used_minutes: number;
  pending_minutes: number;
  available_minutes: number;
  leave_type: LeaveType;
};
export type LeaveRequest = {
  id: string;
  start_date: string;
  end_date: string;
  requested_minutes: number;
  reason: string;
  status: string;
  version: number;
};
export type Ticket = {
  id: string;
  ticket_number: string;
  category: string;
  priority: string;
  status: string;
  title: string;
  description: string;
  version: number;
};
export type TicketQueue = Pick<Ticket, "id" | "ticket_number" | "category" | "priority" | "title">;
export type Notification = {
  id: string;
  notification_type: string;
  title: string;
  body: string;
  read_at: string | null;
  created_at: string;
};
export type Audit = {
  id: string;
  action: string;
  resource_type: string;
  outcome: string;
  created_at: string;
};

function headers(token: string, extra: HeadersInit = {}): HeadersInit {
  return { Authorization: `Bearer ${token}`, ...extra };
}
function key(): string {
  return crypto.randomUUID();
}

export const business = {
  summary: (token: string) =>
    fetchJson<Record<string, number>>("/api/v1/dashboard/summary", { headers: headers(token) }),
  profile: (token: string) =>
    fetchJson<Employee>("/api/v1/employees/me", { headers: headers(token) }),
  salary: (token: string) =>
    fetchJson<{ amount_cents: number; currency: string; effective_start: string }>(
      "/api/v1/salaries/me",
      { headers: headers(token) },
    ),
  leaveTypes: (token: string) =>
    fetchJson<LeaveType[]>("/api/v1/leave/types", { headers: headers(token) }),
  balances: (token: string) =>
    fetchJson<LeaveBalance[]>("/api/v1/leave/balances/me", { headers: headers(token) }),
  leaves: (token: string) =>
    fetchJson<LeaveRequest[]>("/api/v1/leave/requests/me", { headers: headers(token) }),
  createLeave: (token: string, body: object) =>
    fetchJson<LeaveRequest>("/api/v1/leave/requests", {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  tickets: (token: string) =>
    fetchJson<Ticket[]>("/api/v1/tickets/me", { headers: headers(token) }),
  createTicket: (token: string, body: object) =>
    fetchJson<Ticket>("/api/v1/tickets", {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  notifications: (token: string) =>
    fetchJson<Notification[]>("/api/v1/notifications/me", { headers: headers(token) }),
  readNotification: (token: string, id: string) =>
    fetchJson<void>(`/api/v1/notifications/${id}/read`, {
      method: "POST",
      headers: headers(token),
    }),
  users: (token: string) => fetchJson<User[]>("/api/v1/admin/users", { headers: headers(token) }),
  changeRole: (token: string, id: string, role_code: string) =>
    fetchJson<User>(`/api/v1/admin/users/${id}/role`, {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json" }),
      body: JSON.stringify({ role_code }),
    }),
  deactivateUser: (token: string, id: string) =>
    fetchJson<void>(`/api/v1/admin/users/${id}/deactivate`, {
      method: "POST",
      headers: headers(token),
    }),
  audit: (token: string) => fetchJson<Audit[]>("/api/v1/audit-logs", { headers: headers(token) }),
  team: (token: string) =>
    fetchJson<Employee[]>("/api/v1/employees/me/team", { headers: headers(token) }),
  approvals: (token: string) =>
    fetchJson<LeaveRequest[]>("/api/v1/leave/requests/team", { headers: headers(token) }),
  employees: (token: string, search = "") =>
    fetchJson<PageResult<Employee>>(
      `/api/v1/employees?limit=100${search ? `&search=${encodeURIComponent(search)}` : ""}`,
      { headers: headers(token) },
    ),
  departments: (token: string) =>
    fetchJson<PageResult<Department>>("/api/v1/departments?limit=100", { headers: headers(token) }),
  createDepartment: (token: string, body: object) =>
    fetchJson<Department>("/api/v1/departments", {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  updateDepartment: (token: string, id: string, body: object) =>
    fetchJson<Department>(`/api/v1/departments/${id}`, {
      method: "PATCH",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  createEmployee: (token: string, body: object) =>
    fetchJson<Employee>("/api/v1/employees", {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  updateEmployee: (token: string, id: string, body: object) =>
    fetchJson<Employee>(`/api/v1/employees/${id}`, {
      method: "PATCH",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify(body),
    }),
  decide: (token: string, id: string, action: "approve" | "reject") =>
    fetchJson<LeaveRequest>(`/api/v1/leave/requests/${id}/${action}`, {
      method: "POST",
      headers: headers(token, { "Content-Type": "application/json", "Idempotency-Key": key() }),
      body: JSON.stringify({
        reason: action === "approve" ? "Approved in portal." : "Rejected in portal.",
      }),
    }),
  ticketQueue: (token: string) =>
    fetchJson<TicketQueue[]>("/api/v1/tickets/queue/unassigned", { headers: headers(token) }),
  assignTicket: (token: string, id: string) =>
    fetchJson<Ticket>(`/api/v1/tickets/${id}/assign-self`, {
      method: "POST",
      headers: headers(token, { "Idempotency-Key": key() }),
    }),
  updateTicket: (token: string, id: string, body: object) =>
    fetchJson<Ticket>(`/api/v1/tickets/${id}`, {
      method: "PATCH",
      headers: headers(token, { "Content-Type": "application/json" }),
      body: JSON.stringify(body),
    }),
};

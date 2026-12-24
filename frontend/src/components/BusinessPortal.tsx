import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import {
  business,
  type Department,
  type Employee,
  type LeaveBalance,
  type LeaveRequest,
  type Notification,
  type Ticket,
  type TicketQueue,
  type User,
} from "../api/business";
import { ApiError } from "../api/client";
import type { AuthenticatedUser } from "../api/auth";
import { AiAssistant } from "./AiAssistant";

type Page =
  | "dashboard"
  | "profile"
  | "salary"
  | "leaves"
  | "tickets"
  | "notifications"
  | "team"
  | "approvals"
  | "users"
  | "audit"
  | "people"
  | "assistant";
const allowed: Record<Page, string | undefined> = {
  dashboard: undefined,
  profile: undefined,
  salary: "salary.read.self",
  leaves: undefined,
  tickets: undefined,
  notifications: undefined,
  team: "employee.read.team",
  approvals: "leave.read.team",
  users: "admin.users.manage",
  audit: "audit.read",
  people: "employee.manage",
  assistant: "ai.chat.use",
};
const labels: Record<Page, string> = {
  dashboard: "Dashboard",
  profile: "My Profile",
  salary: "My Salary",
  leaves: "My Leave",
  tickets: "My IT Tickets",
  notifications: "Notifications",
  team: "My Team",
  approvals: "Leave Approvals",
  users: "User Administration",
  audit: "Audit Log",
  people: "People & Departments",
  assistant: "AI Assistant",
};

export function BusinessPortal({
  token,
  user,
  onUnauthorized,
}: {
  token: string;
  user: AuthenticatedUser;
  onUnauthorized: () => void;
}) {
  const [page, setPage] = useState<Page>("dashboard");
  const [data, setData] = useState<unknown>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    if (page === "assistant") {
      setData(null);
      setLoading(false);
      return;
    }
    try {
      const fetcher = {
        dashboard: business.summary,
        profile: business.profile,
        salary: business.salary,
        leaves: business.leaves,
        tickets: business.tickets,
        notifications: business.notifications,
        team: business.team,
        approvals: business.approvals,
        users: business.users,
        audit: business.audit,
        people: business.employees,
      }[page];
      setData(await fetcher(token));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) onUnauthorized();
      else setError(e instanceof Error ? e.message : "Unable to load this page.");
    } finally {
      setLoading(false);
    }
  }, [onUnauthorized, page, token]);
  useEffect(() => {
    void load();
  }, [load]);
  const go = (next: Page) => {
    setPage(next);
    setData(null);
    setLoading(true);
  };
  return (
    <div className="portal">
      <aside className="sidebar">
        <strong>Company AI</strong>
        <span className="role-badge">{user.role_code}</span>
        {(Object.keys(labels) as Page[])
          .filter((x) => !allowed[x] || user.permissions.includes(allowed[x]!))
          .map((x) => (
            <button
              className={page === x ? "nav-active" : ""}
              key={x}
              onClick={() => go(x)}
              type="button"
            >
              {labels[x]}
            </button>
          ))}
      </aside>
      <main className="portal-main">
        <header className="portal-title">
          <div>
            <p className="eyebrow">Enterprise portal</p>
            <h1>{labels[page]}</h1>
          </div>
          <span>{user.username}</span>
        </header>
        {loading ? (
          <p className="status status-loading">Loading authorized information…</p>
        ) : error ? (
          <p className="form-error" role="alert">
            {error}
          </p>
        ) : page === "assistant" ? (
          <AiAssistant token={token} onUnauthorized={onUnauthorized} />
        ) : (
          <PageBody page={page} data={data} token={token} reload={load} />
        )}
      </main>
    </div>
  );
}

function PageBody({
  page,
  data,
  token,
  reload,
}: {
  page: Page;
  data: unknown;
  token: string;
  reload: () => Promise<void>;
}) {
  if (page === "dashboard")
    return (
      <div className="dashboard-grid">
        {Object.entries(data as Record<string, number>).map(([name, value]) => (
          <article className="card" key={name}>
            <h2>{name.replaceAll("_", " ")}</h2>
            <p className="metric">{value}</p>
          </article>
        ))}
      </div>
    );
  if (page === "profile") {
    const x = data as Employee;
    return (
      <article className="card">
        <dl>
          <div>
            <dt>Employee number</dt>
            <dd>{x.employee_number}</dd>
          </div>
          <div>
            <dt>Name</dt>
            <dd>
              {x.first_name} {x.last_name}
            </dd>
          </div>
          <div>
            <dt>Department</dt>
            <dd>{x.department.name}</dd>
          </div>
          <div>
            <dt>Designation</dt>
            <dd>{x.job_title}</dd>
          </div>
          <div>
            <dt>Email</dt>
            <dd>{x.email}</dd>
          </div>
        </dl>
      </article>
    );
  }
  if (page === "salary") {
    const x = data as { amount_cents: number; currency: string; effective_start: string };
    return (
      <article className="card confidential">
        <h2>Confidential salary</h2>
        <p className="metric">
          {x.currency}{" "}
          {(x.amount_cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2 })}
        </p>
        <p>Effective from {x.effective_start}</p>
      </article>
    );
  }
  if (page === "leaves") return <Leaves token={token} items={data as LeaveRequest[]} />;
  if (page === "tickets") return <Tickets token={token} items={data as Ticket[]} />;
  if (page === "notifications")
    return <Notifications token={token} items={data as Notification[]} reload={reload} />;
  if (page === "team")
    return (
      <Table
        rows={data as Employee[]}
        fields={["employee_number", "first_name", "last_name", "job_title", "status"]}
      />
    );
  if (page === "approvals")
    return <Approvals token={token} items={data as LeaveRequest[]} reload={reload} />;
  if (page === "users") return <UserManagement token={token} users={data as User[]} />;
  if (page === "people")
    return <PeopleManagement token={token} initial={data as { items: Employee[] } | null} />;
  return (
    <Table rows={data as object[]} fields={["action", "resource_type", "outcome", "created_at"]} />
  );
}

function PeopleManagement({
  token,
  initial,
}: {
  token: string;
  initial: { items: Employee[] } | null;
}) {
  const [employees, setEmployees] = useState(initial?.items ?? []);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const refresh = useCallback(
    async (term = search) => {
      const [employeePage, departmentPage] = await Promise.all([
        business.employees(token, term),
        business.departments(token),
      ]);
      setEmployees(employeePage.items);
      setDepartments(departmentPage.items);
    },
    [search, token],
  );
  useEffect(() => {
    void refresh("");
  }, [refresh]);
  async function addDepartment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await business.createDepartment(token, { code: form.get("code"), name: form.get("name") });
    event.currentTarget.reset();
    setMessage("Department created.");
    await refresh();
  }
  async function addEmployee(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await business.createEmployee(token, {
      employee_number: form.get("employee_number"),
      department_id: form.get("department_id"),
      manager_id: form.get("manager_id") || null,
      first_name: form.get("first_name"),
      last_name: form.get("last_name"),
      email: form.get("email"),
      job_title: form.get("job_title"),
      status: "ACTIVE",
      hire_date: form.get("hire_date"),
    });
    event.currentTarget.reset();
    setMessage("Employee created.");
    await refresh();
  }
  async function editTitle(employee: Employee) {
    const jobTitle = window.prompt("Job title", employee.job_title);
    if (!jobTitle || jobTitle === employee.job_title) return;
    await business.updateEmployee(token, employee.id, {
      job_title: jobTitle,
      version: employee.version,
    });
    setMessage("Employee updated.");
    await refresh();
  }
  async function editDepartment(department: Department) {
    const name = window.prompt("Department name", department.name);
    if (!name || name === department.name) return;
    await business.updateDepartment(token, department.id, { name });
    setMessage("Department updated.");
    await refresh();
  }
  return (
    <>
      {message && <p className="status status-loading">{message}</p>}
      <section className="dashboard-grid">
        <form className="business-form" onSubmit={addDepartment}>
          <h2>Create department</h2>
          <label>
            Code
            <input name="code" required pattern="[A-Z0-9_-]+" maxLength={20} />
          </label>
          <label>
            Name
            <input name="name" required maxLength={100} />
          </label>
          <button>Create department</button>
        </form>
        <form className="business-form" onSubmit={addEmployee}>
          <h2>Create employee</h2>
          <label>
            Employee number
            <input name="employee_number" required maxLength={30} />
          </label>
          <label>
            First name
            <input name="first_name" required />
          </label>
          <label>
            Last name
            <input name="last_name" required />
          </label>
          <label>
            Email
            <input name="email" type="email" required />
          </label>
          <label>
            Job title
            <input name="job_title" required />
          </label>
          <label>
            Hire date
            <input name="hire_date" type="date" required />
          </label>
          <label>
            Department
            <select name="department_id" required>
              {departments.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.code} — {item.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Manager
            <select name="manager_id">
              <option value="">No manager</option>
              {employees.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.employee_number} — {item.first_name} {item.last_name}
                </option>
              ))}
            </select>
          </label>
          <button>Create employee</button>
        </form>
      </section>
      <form
        className="search-form"
        onSubmit={(event) => {
          event.preventDefault();
          void refresh(search);
        }}
      >
        <label>
          Filter employees
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Name, email, or employee number"
          />
        </label>
        <button>Search</button>
      </form>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Department</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {departments.map((item) => (
              <tr key={item.id}>
                <td>
                  {item.code} — {item.name}
                </td>
                <td>{item.is_active ? "Active" : "Inactive"}</td>
                <td>
                  <button onClick={() => void editDepartment(item)}>Edit name</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Employee</th>
              <th>Department</th>
              <th>Job title</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {employees.map((item) => (
              <tr key={item.id}>
                <td>
                  {item.employee_number} — {item.first_name} {item.last_name}
                </td>
                <td>{item.department.name}</td>
                <td>{item.job_title}</td>
                <td>{item.status}</td>
                <td>
                  <button onClick={() => void editTitle(item)}>Edit title</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Leaves({ token, items }: { token: string; items: LeaveRequest[] }) {
  const [types, setTypes] = useState<LeaveBalance[]>([]);
  const [requests, setRequests] = useState(items);
  const [submitting, setSubmitting] = useState(false);
  useEffect(() => {
    void business.balances(token).then(setTypes);
  }, [token]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setSubmitting(true);
    try {
      const created = await business.createLeave(token, {
        leave_type_id: f.get("leave_type_id"),
        start_date: f.get("start_date"),
        end_date: f.get("end_date"),
        reason: f.get("reason"),
      });
      e.currentTarget.reset();
      setRequests((current) => [created, ...current]);
    } finally {
      setSubmitting(false);
    }
  }
  return (
    <>
      <section className="dashboard-grid">
        {types.map((x) => (
          <article className="card" key={x.leave_type.id}>
            <h2>{x.leave_type.name}</h2>
            <p>Available: {x.available_minutes / 480} days</p>
            <p>Pending: {x.pending_minutes / 480} days</p>
          </article>
        ))}
      </section>
      <form className="business-form" onSubmit={submit}>
        <h2>Apply for leave</h2>
        <label>
          Leave type
          <select name="leave_type_id" required>
            {types.map((x) => (
              <option value={x.leave_type.id} key={x.leave_type.id}>
                {x.leave_type.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Start date
          <input name="start_date" type="date" required />
        </label>
        <label>
          End date
          <input name="end_date" type="date" required />
        </label>
        <label>
          Reason
          <textarea name="reason" required maxLength={1000} />
        </label>
        <button disabled={submitting}>{submitting ? "Submitting…" : "Submit leave request"}</button>
      </form>
      <Table
        rows={requests}
        fields={["start_date", "end_date", "requested_minutes", "status", "reason"]}
      />
    </>
  );
}
function Tickets({ token, items }: { token: string; items: Ticket[] }) {
  const [tickets, setTickets] = useState(items);
  const [submitting, setSubmitting] = useState(false);
  const [queue, setQueue] = useState<TicketQueue[]>([]);
  const [assigned, setAssigned] = useState<Ticket | null>(null);
  useEffect(() => {
    void business
      .ticketQueue(token)
      .then(setQueue)
      .catch(() => setQueue([]));
  }, [token]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setSubmitting(true);
    try {
      const created = await business.createTicket(token, {
        category: f.get("category"),
        priority: f.get("priority"),
        title: f.get("title"),
        description: f.get("description"),
      });
      e.currentTarget.reset();
      setTickets((current) => [created, ...current]);
    } finally {
      setSubmitting(false);
    }
  }
  return (
    <>
      <form className="business-form" onSubmit={submit}>
        <h2>Create IT ticket</h2>
        <label>
          Category
          <select name="category">
            <option>ACCESS</option>
            <option>HARDWARE</option>
            <option>SOFTWARE</option>
          </select>
        </label>
        <label>
          Priority
          <select name="priority">
            <option>LOW</option>
            <option>MEDIUM</option>
            <option>HIGH</option>
            <option>CRITICAL</option>
          </select>
        </label>
        <label>
          Title
          <input name="title" required maxLength={200} />
        </label>
        <label>
          Description
          <textarea name="description" required maxLength={4000} />
        </label>
        <button disabled={submitting}>{submitting ? "Creating…" : "Create ticket"}</button>
      </form>
      <Table rows={tickets} fields={["ticket_number", "title", "priority", "status"]} />
      {queue.length > 0 && (
        <section className="list" aria-label="Unassigned ticket queue">
          <h2>Unassigned ticket queue</h2>
          {queue.map((ticket) => (
            <article className="card" key={ticket.id}>
              <h3>{ticket.title}</h3>
              <p>
                {ticket.ticket_number} — {ticket.priority}
              </p>
              <button
                onClick={() =>
                  void business.assignTicket(token, ticket.id).then((result) => {
                    setAssigned(result);
                    setQueue((current) => current.filter((item) => item.id !== ticket.id));
                  })
                }
              >
                Assign to me
              </button>
            </article>
          ))}
        </section>
      )}
      {assigned && (
        <section className="card" aria-label="Assigned ticket">
          <h2>Assigned ticket</h2>
          <p>{assigned.title}</p>
          {assigned.status === "IN_PROGRESS" && (
            <button
              onClick={() =>
                void business
                  .updateTicket(token, assigned.id, {
                    status: "RESOLVED",
                    version: assigned.version,
                  })
                  .then(setAssigned)
              }
            >
              Resolve assigned ticket
            </button>
          )}
          {assigned.status === "RESOLVED" && <p>RESOLVED</p>}
        </section>
      )}
    </>
  );
}

function UserManagement({ token, users }: { token: string; users: User[] }) {
  const [items, setItems] = useState(users);
  const [message, setMessage] = useState<string | null>(null);
  async function setRole(user: User, role_code: string) {
    const updated = await business.changeRole(token, user.id, role_code);
    setItems((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    setMessage(`${updated.username} role updated.`);
  }
  async function deactivate(user: User) {
    await business.deactivateUser(token, user.id);
    setItems((current) =>
      current.map((item) => (item.id === user.id ? { ...item, is_active: false } : item)),
    );
    setMessage(`${user.username} deactivated.`);
  }
  return (
    <>
      {message && <p className="status status-loading">{message}</p>}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Username</th>
              <th>Role</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((user) => (
              <tr key={user.id}>
                <td>{user.username}</td>
                <td>{user.role_code}</td>
                <td>{user.is_active ? "Active" : "Inactive"}</td>
                <td>
                  <button
                    onClick={() =>
                      void setRole(user, user.role_code === "MANAGER" ? "EMPLOYEE" : "MANAGER")
                    }
                  >
                    {user.role_code === "MANAGER" ? "Make employee" : "Make manager"}
                  </button>
                  {user.is_active && (
                    <button onClick={() => void deactivate(user)}>Deactivate</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
function Notifications({
  token,
  items,
  reload,
}: {
  token: string;
  items: Notification[];
  reload: () => Promise<void>;
}) {
  return (
    <div className="list">
      {items.length ? (
        items.map((x) => (
          <article className="card" key={x.id}>
            <h2>{x.title}</h2>
            <p>{x.body}</p>
            <p>{x.read_at ? "Read" : "Unread"}</p>
            {!x.read_at && (
              <button onClick={() => void business.readNotification(token, x.id).then(reload)}>
                Mark as read
              </button>
            )}
          </article>
        ))
      ) : (
        <p className="status status-loading">No notifications.</p>
      )}
    </div>
  );
}
function Approvals({
  token,
  items,
  reload,
}: {
  token: string;
  items: LeaveRequest[];
  reload: () => Promise<void>;
}) {
  return (
    <div className="list">
      {items.length ? (
        items.map((x) => (
          <article className="card" key={x.id}>
            <h2>
              {x.start_date} to {x.end_date}
            </h2>
            <p>{x.reason}</p>
            <button onClick={() => void business.decide(token, x.id, "approve").then(reload)}>
              Approve
            </button>
            <button
              className="secondary"
              onClick={() => void business.decide(token, x.id, "reject").then(reload)}
            >
              Reject
            </button>
          </article>
        ))
      ) : (
        <p className="status status-loading">No pending authorized approvals.</p>
      )}
    </div>
  );
}
function Table({ rows, fields }: { rows: object[] | null; fields: string[] }) {
  return rows?.length ? (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {fields.map((x) => (
              <th key={x}>{x.replaceAll("_", " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {fields.map((x) => (
                <td key={x}>{String((row as Record<string, unknown>)[x] ?? "—")}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <p className="status status-loading">No authorized records found.</p>
  );
}

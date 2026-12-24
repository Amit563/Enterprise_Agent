import { expect, test } from "@playwright/test";

const password = "A secure E2E synthetic password 2026!";

async function login(page: import("@playwright/test").Page, username: string) {
  await page.goto("/");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
}

async function logout(page: import("@playwright/test").Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
}

test.describe.serial("business portal workflows", () => {
  test("employee submits leave and creates a ticket", async ({ page }) => {
    await login(page, "e2e-employee");

    await page.getByRole("button", { name: "My Leave" }).click();
    await page.getByLabel("Start date").fill("2027-02-01");
    await page.getByLabel("End date").fill("2027-02-01");
    await page.getByLabel("Reason").fill("E2E manager approval coverage");
    const leaveResponse = page.waitForResponse(
      (response) => response.url().endsWith("/api/v1/leave/requests") && response.status() === 201,
    );
    await page.getByRole("button", { name: "Submit leave request" }).click();
    expect((await leaveResponse).ok()).toBeTruthy();

    await page.getByRole("button", { name: "My IT Tickets" }).click();
    await page.getByLabel("Title").fill("E2E assigned ticket");
    await page.getByLabel("Description").fill("E2E admin assignment and resolution coverage.");
    const ticketResponse = page.waitForResponse(
      (response) => response.url().endsWith("/api/v1/tickets") && response.status() === 201,
    );
    await page.getByRole("button", { name: "Create ticket" }).click();
    expect((await ticketResponse).ok()).toBeTruthy();
    await logout(page);
  });

  test("manager approves the team leave request", async ({ page }) => {
    await login(page, "e2e-manager");
    await page.getByRole("button", { name: "Leave Approvals" }).click();
    await expect(page.getByText("E2E manager approval coverage")).toBeVisible();
    await page.getByRole("button", { name: "Approve" }).click();
    await expect(page.getByText("No pending authorized approvals.")).toBeVisible();
    await logout(page);
  });

  test("HR manages a department and employee", async ({ page }) => {
    await login(page, "e2e-hr");
    await page.getByRole("button", { name: "People & Departments" }).click();
    await page
      .getByRole("heading", { name: "Create department" })
      .locator("..")
      .getByLabel("Code")
      .fill("E2EHR");
    await page
      .getByRole("heading", { name: "Create department" })
      .locator("..")
      .getByLabel("Name")
      .fill("E2E HR Department");
    const departmentResponse = page.waitForResponse(
      (response) => response.url().endsWith("/api/v1/departments") && response.status() === 201,
    );
    await page.getByRole("button", { name: "Create department" }).click();
    expect((await departmentResponse).ok()).toBeTruthy();
    await page.getByRole("button", { name: "Dashboard" }).click();
    await page.getByRole("button", { name: "People & Departments" }).click();

    const employeeForm = page.getByRole("heading", { name: "Create employee" }).locator("..");
    await employeeForm.getByLabel("Employee number").fill("E2E-HR-NEW");
    await employeeForm.getByLabel("First name").fill("New");
    await employeeForm.getByLabel("Last name").fill("Hire");
    await employeeForm.getByLabel("Email").fill("e2e-hr-new@example.test");
    await employeeForm.getByLabel("Job title").fill("E2E New Hire");
    await employeeForm.getByLabel("Hire date").fill("2027-01-02");
    await expect(employeeForm.getByLabel("Department")).toContainText("E2EHR — E2E HR Department");
    await employeeForm
      .getByLabel("Department")
      .selectOption({ label: "E2EHR — E2E HR Department" });
    const employeeResponse = page.waitForResponse(
      (response) => response.url().endsWith("/api/v1/employees") && response.status() === 201,
    );
    await employeeForm.getByRole("button", { name: "Create employee" }).click();
    expect((await employeeResponse).ok()).toBeTruthy();
    await page.getByLabel("Filter employees").fill("E2E-HR-NEW");
    await page.getByRole("button", { name: "Search" }).click();
    await expect(page.getByRole("cell", { name: "E2E-HR-NEW — New Hire" })).toBeVisible();
    await logout(page);
  });

  test("admin manages a user and assigned ticket", async ({ page }) => {
    await login(page, "e2e-admin");
    await page.getByRole("button", { name: "My IT Tickets" }).click();
    await expect(page.getByRole("heading", { name: "Unassigned ticket queue" })).toBeVisible();
    await page.getByRole("button", { name: "Assign to me" }).click();
    await expect(page.getByRole("button", { name: "Resolve assigned ticket" })).toBeVisible();
    await page.getByRole("button", { name: "Resolve assigned ticket" }).click();
    await expect(page.getByText("RESOLVED")).toBeVisible();

    await page.getByRole("button", { name: "User Administration" }).click();
    const target = page.getByRole("row", { name: /e2e-user-target/ });
    await target.getByRole("button", { name: "Make manager" }).click();
    await expect(target).toContainText("MANAGER");
    await target.getByRole("button", { name: "Deactivate" }).click();
    await expect(target).toContainText("Inactive");
    await logout(page);
  });

  test("unauthorized pages are hidden and protected API rejects an unauthenticated request", async ({
    page,
  }) => {
    await login(page, "e2e-employee");
    await expect(page.getByRole("button", { name: "People & Departments" })).toHaveCount(0);
    await expect(page.getByRole("button", { name: "User Administration" })).toHaveCount(0);
    const status = await page.evaluate(
      async () =>
        (await fetch("http://127.0.0.1:8001/api/v1/admin/users", { credentials: "omit" })).status,
    );
    expect(status).toBe(401);
  });

  test("employee uses the deterministic local assistant test provider", async ({ page }) => {
    await login(page, "e2e-employee");
    await page.getByRole("button", { name: "AI Assistant" }).click();
    await expect(page.getByText("AVAILABLE")).toBeVisible();
    await page.getByLabel("Ask a general question").fill("What is machine learning?");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByText(/Mock Company AI response/)).toBeVisible();
    await page.getByRole("button", { name: "Clear conversation" }).click();
    await expect(page.getByText(/Company knowledge and business actions/)).toBeVisible();
    await logout(page);
  });
});

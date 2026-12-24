import { expect, test } from "@playwright/test";

const password = "A secure E2E synthetic password 2026!";

async function login(page: import("@playwright/test").Page, username = "e2e-employee") {
  await page.goto("/");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

test("login page rejects invalid and inactive users", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Company AI" })).toBeVisible();
  await page.getByLabel("Username").fill("e2e-employee");
  await page.getByLabel("Password").fill("invalid");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toContainText("Invalid username or password.");
  await page.getByLabel("Username").fill("e2e-inactive");
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toContainText("Invalid username or password.");
});

test("browser session rotates, restores, protects storage, and logs out", async ({
  page,
  context,
}) => {
  await login(page);
  await expect(page.getByRole("heading", { name: "Welcome, e2e-employee" })).toBeVisible();
  expect(
    await page.evaluate(() => ({ local: localStorage.length, session: sessionStorage.length })),
  ).toEqual({ local: 0, session: 0 });
  const cookies = await context.cookies("http://127.0.0.1:8001/api/v1/auth");
  const refresh = cookies.find((cookie) => cookie.name === "company_ai_refresh");
  expect(refresh?.httpOnly).toBeTruthy();
  expect(refresh?.path).toBe("/api/v1/auth");
  const csrf = cookies.find((cookie) => cookie.name === "company_ai_csrf");
  expect(csrf?.httpOnly).toBeFalsy();
  expect(csrf?.path).toBe("/");
  const before = refresh?.value;
  await page.reload();
  await expect(page.getByRole("heading", { name: "Welcome, e2e-employee" })).toBeVisible();
  const after = (await context.cookies("http://127.0.0.1:8001/api/v1/auth")).find(
    (cookie) => cookie.name === "company_ai_refresh",
  )?.value;
  expect(after).not.toBe(before);
  await expect(page.getByRole("button", { name: "Sign out" })).toBeEnabled();
  const csrfValue = (await context.cookies("http://127.0.0.1:8001/api/v1/auth")).find(
    (cookie) => cookie.name === "company_ai_csrf",
  )?.value;
  const csrfStatus = await page.evaluate(
    async () =>
      (
        await fetch("http://127.0.0.1:8001/api/v1/auth/refresh", {
          method: "POST",
          credentials: "include",
        })
      ).status,
  );
  expect(csrfStatus).toBe(403);
  expect(csrfValue).toBeTruthy();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
  expect(
    await page.evaluate(
      async () =>
        (await fetch("http://127.0.0.1:8001/api/v1/__test__/protected", { credentials: "include" }))
          .status,
    ),
  ).toBe(401);
});

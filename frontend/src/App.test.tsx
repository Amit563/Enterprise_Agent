import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as authApi from "./api/auth";
import { business } from "./api/business";
import App from "./App";

describe("App authentication", () => {
  afterEach(() => vi.restoreAllMocks());

  it("renders sign-in when no refresh session can be restored", async () => {
    vi.spyOn(authApi, "refresh").mockRejectedValue(new Error("No session"));

    render(<App />);

    expect(await screen.findByRole("heading", { name: "Company AI" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("keeps the access token in application state after login", async () => {
    vi.spyOn(authApi, "refresh").mockRejectedValue(new Error("No session"));
    vi.spyOn(authApi, "login").mockResolvedValue({
      access_token: "memory-only-access-token",
      token_type: "bearer",
      user: { id: "u1", username: "synthetic", role_code: "HR", permissions: ["employee.manage"] },
    });
    vi.spyOn(business, "summary").mockResolvedValue({ unread_notifications: 0 });

    render(<App />);
    await screen.findByRole("button", { name: "Sign in" });
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "synthetic" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "password" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.getByText("HR")).toBeInTheDocument();
  });

  it("clears authenticated state after logout", async () => {
    vi.spyOn(authApi, "refresh").mockResolvedValue({
      access_token: "token",
      token_type: "bearer",
      user: { id: "u1", username: "synthetic", role_code: "EMPLOYEE", permissions: [] },
    });
    vi.spyOn(authApi, "logout").mockResolvedValue({ status: "logged_out" });

    render(<App />);
    const logoutButton = await screen.findByRole("button", { name: "Sign out" });
    fireEvent.click(logoutButton);

    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument(),
    );
  });
});

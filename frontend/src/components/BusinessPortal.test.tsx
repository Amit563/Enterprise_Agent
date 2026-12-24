import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { business } from "../api/business";
import * as chat from "../api/chat";
import { BusinessPortal } from "./BusinessPortal";

describe("BusinessPortal HR navigation", () => {
  it("shows the People & Departments interface only for employee-management permission", async () => {
    vi.spyOn(business, "summary").mockResolvedValue({ employee_count: 1 });
    vi.spyOn(business, "employees").mockResolvedValue({
      items: [],
      limit: 100,
      offset: 0,
      total: 0,
    });
    vi.spyOn(business, "departments").mockResolvedValue({
      items: [],
      limit: 100,
      offset: 0,
      total: 0,
    });
    render(
      <BusinessPortal
        token="token"
        user={{ id: "hr", username: "hr", role_code: "HR", permissions: ["employee.manage"] }}
        onUnauthorized={vi.fn()}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "People & Departments" }));
    expect(await screen.findByRole("heading", { name: "Create employee" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Create department" })).toBeInTheDocument();
  });
});

describe("BusinessPortal AI navigation", () => {
  it("shows the AI Assistant only with the chat permission", async () => {
    vi.spyOn(business, "summary").mockResolvedValue({ unread_notifications: 0 });
    vi.spyOn(chat, "aiStatus").mockResolvedValue({
      status: "AVAILABLE",
      provider: "mock",
      model: "qwen2.5:1.5b",
      streaming_enabled: true,
    });
    const { rerender } = render(
      <BusinessPortal
        token="token"
        user={{ id: "employee", username: "employee", role_code: "EMPLOYEE", permissions: [] }}
        onUnauthorized={vi.fn()}
      />,
    );
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "AI Assistant" })).not.toBeInTheDocument();
    rerender(
      <BusinessPortal
        token="token"
        user={{
          id: "employee",
          username: "employee",
          role_code: "EMPLOYEE",
          permissions: ["ai.chat.use"],
        }}
        onUnauthorized={vi.fn()}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "AI Assistant" }));
    expect(await screen.findByRole("heading", { name: "AI Assistant" })).toBeInTheDocument();
  });
});

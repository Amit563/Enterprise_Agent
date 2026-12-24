import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { business } from "../api/business";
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

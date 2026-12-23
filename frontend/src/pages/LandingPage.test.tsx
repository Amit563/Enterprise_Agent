import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/client";
import * as systemApi from "../api/system";
import { LandingPage } from "./LandingPage";

describe("LandingPage", () => {
  afterEach(() => vi.restoreAllMocks());

  it("renders the landing page and connected state", async () => {
    vi.spyOn(systemApi, "getApplicationInfo").mockResolvedValue({
      name: "Company AI",
      version: "0.1.0",
      status: "running",
    });
    vi.spyOn(systemApi, "getLiveness").mockResolvedValue({ status: "healthy" });
    vi.spyOn(systemApi, "getReadiness").mockResolvedValue({
      status: "ready",
      checks: { application: "healthy" },
    });

    render(<LandingPage />);

    expect(screen.getByRole("heading", { name: "Company AI" })).toBeInTheDocument();
    expect(await screen.findByText("Backend connected and ready.")).toBeInTheDocument();
    expect(screen.getByText("0.1.0")).toBeInTheDocument();
  });

  it("shows a loading state before the backend resolves", () => {
    vi.spyOn(systemApi, "getApplicationInfo").mockReturnValue(new Promise(() => undefined));
    vi.spyOn(systemApi, "getLiveness").mockReturnValue(new Promise(() => undefined));
    vi.spyOn(systemApi, "getReadiness").mockReturnValue(new Promise(() => undefined));

    render(<LandingPage />);

    expect(screen.getByText("Checking backend connection…")).toBeInTheDocument();
  });

  it("shows a disconnected state when the backend fails", async () => {
    vi.spyOn(systemApi, "getApplicationInfo").mockRejectedValue(
      new ApiError("Unable to connect to the local backend."),
    );
    vi.spyOn(systemApi, "getLiveness").mockResolvedValue({ status: "healthy" });
    vi.spyOn(systemApi, "getReadiness").mockResolvedValue({
      status: "ready",
      checks: { application: "healthy" },
    });

    render(<LandingPage />);

    expect(await screen.findByText("Backend unavailable.")).toBeInTheDocument();
    expect(screen.getByText("Unable to connect to the local backend.")).toBeInTheDocument();
  });
});

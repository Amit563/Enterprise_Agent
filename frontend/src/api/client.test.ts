import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchJson } from "./client";

describe("fetchJson", () => {
  afterEach(() => vi.restoreAllMocks());

  it("returns a parsed success response", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: "healthy" }), {
          status: 200,
          headers: { "Content-Type": "application/json", "X-Request-ID": "request-id" },
        }),
      ),
    );

    await expect(fetchJson<{ status: string }>("/health/live")).resolves.toEqual({
      status: "healthy",
    });
  });

  it("returns user-friendly errors for failed responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Not ready" }), {
          status: 503,
          headers: { "Content-Type": "application/json", "X-Request-ID": "request-id" },
        }),
      ),
    );

    await expect(fetchJson("/health/ready")).rejects.toMatchObject({
      message: "Not ready",
      status: 503,
      requestId: "request-id",
    });
  });

  it("rejects invalid JSON responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response("not-json", {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(fetchJson("/health/live")).rejects.toThrow("invalid JSON");
  });

  it("reports request timeout", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new DOMException("Aborted", "AbortError")));

    await expect(fetchJson("/health/live", 1)).rejects.toThrow("timed out");
  });
});

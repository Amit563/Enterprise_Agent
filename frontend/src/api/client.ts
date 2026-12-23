const DEFAULT_TIMEOUT_MS = 5_000;

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status?: number,
    public readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export async function fetchJson<T>(path: string, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${baseUrl}${path}`, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });
    const requestId = response.headers.get("X-Request-ID") ?? undefined;
    const contentType = response.headers.get("content-type") ?? "";

    if (!contentType.includes("application/json")) {
      throw new ApiError("The backend returned an invalid response.", response.status, requestId);
    }

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new ApiError("The backend returned invalid JSON.", response.status, requestId);
    }

    if (!response.ok) {
      const detail = isProblemDetail(payload) ? payload.detail : "The backend request failed.";
      throw new ApiError(detail, response.status, requestId);
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("The backend request timed out.");
    }
    throw new ApiError("Unable to connect to the local backend.");
  } finally {
    window.clearTimeout(timeout);
  }
}

function isProblemDetail(value: unknown): value is { detail: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    "detail" in value &&
    typeof value.detail === "string"
  );
}

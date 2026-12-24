import { ApiError, fetchJson } from "./client";

export interface AiStatus {
  status: "DISABLED" | "AVAILABLE" | "UNAVAILABLE" | "MODEL_MISSING" | "BUSY";
  provider: string;
  model: string;
  streaming_enabled: boolean;
}

export interface ChatResponse {
  response: string;
  model: string;
  request_id: string;
  latency_ms: number;
}

const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

export function aiStatus(token: string): Promise<AiStatus> {
  return fetchJson<AiStatus>("/api/v1/ai/status", {
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function generate(token: string, message: string): Promise<ChatResponse> {
  return fetchJson<ChatResponse>(
    "/api/v1/chat/generate",
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    },
    125_000,
  );
}

export async function stream(
  token: string,
  message: string,
  onEvent: (name: string, payload: Record<string, unknown>) => void,
  signal: AbortSignal,
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${baseUrl}/api/v1/chat/stream`, {
      method: "POST",
      credentials: "include",
      headers: {
        Accept: "text/event-stream",
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message }),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError("Unable to connect to the local backend.");
  }
  if (!response.ok || !response.body) {
    let detail = "The AI assistant is temporarily unavailable. Please try again later.";
    try {
      const payload = (await response.json()) as { detail?: string };
      detail = payload.detail ?? detail;
    } catch {
      // Safe generic detail remains in use.
    }
    throw new ApiError(detail, response.status, response.headers.get("X-Request-ID") ?? undefined);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";
      for (const raw of events) {
        const event = raw.match(/^event: (.+)$/m)?.[1];
        const data = raw.match(/^data: (.+)$/m)?.[1];
        if (!event || !data) continue;
        try {
          onEvent(event, JSON.parse(data) as Record<string, unknown>);
        } catch {
          throw new ApiError("The backend returned an invalid streaming response.");
        }
      }
      if (done) return;
    }
  } finally {
    reader.releaseLock();
  }
}

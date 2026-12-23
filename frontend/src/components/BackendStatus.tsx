import type { ApiError } from "../api/client";

export type BackendState = "loading" | "connected" | "disconnected";

interface BackendStatusProps {
  state: BackendState;
  error?: ApiError | null;
}

export function BackendStatus({ state, error }: BackendStatusProps) {
  if (state === "loading") {
    return (
      <p className="status status-loading" role="status">
        Checking backend connection…
      </p>
    );
  }

  if (state === "connected") {
    return (
      <p className="status status-connected" role="status">
        Backend connected and ready.
      </p>
    );
  }

  return (
    <div className="status status-disconnected" role="alert">
      <strong>Backend unavailable.</strong>
      <span>{error?.message ?? "Unable to reach the local backend."}</span>
    </div>
  );
}

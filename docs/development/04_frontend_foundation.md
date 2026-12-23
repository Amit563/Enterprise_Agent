# Frontend Foundation

The frontend is a small React + TypeScript + Vite application. It contains a responsive landing page, header, footer, backend status component, and native Fetch API client.

The API client reads `VITE_API_BASE_URL`, uses a five-second abort timeout, extracts `X-Request-ID`, handles invalid JSON/non-success/network errors, and exposes a typed `ApiError`. The landing page calls liveness, readiness, and application-info endpoints and displays loading, connected, or unavailable state. It does not implement login, chat, HR, leave, or tickets.
import { useEffect, useState } from "react";

import { ApiError } from "../api/client";
import { getApplicationInfo, getLiveness, getReadiness } from "../api/system";
import { BackendStatus, type BackendState } from "../components/BackendStatus";
import type { ApplicationInfo } from "../types/api";

export function LandingPage() {
  const [state, setState] = useState<BackendState>("loading");
  const [info, setInfo] = useState<ApplicationInfo | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let active = true;

    async function checkBackend() {
      try {
        const [applicationInfo] = await Promise.all([
          getApplicationInfo(),
          getLiveness(),
          getReadiness(),
        ]);
        if (active) {
          setInfo(applicationInfo);
          setState("connected");
        }
      } catch (caught) {
        if (active) {
          setError(
            caught instanceof ApiError
              ? caught
              : new ApiError("Unable to reach the local backend."),
          );
          setState("disconnected");
        }
      }
    }

    void checkBackend();
    return () => {
      active = false;
    };
  }, []);

  return (
    <main className="landing" id="top">
      <section className="hero" aria-labelledby="page-title">
        <p className="eyebrow">Enterprise AI Assistant</p>
        <h1 id="page-title">Company AI</h1>
        <p className="hero-copy">
          A secure, localhost-first foundation for a practical enterprise AI proof of concept.
        </p>
        <BackendStatus state={state} error={error} />
      </section>

      <section className="foundation-grid" aria-label="Application foundation status">
        <article className="card">
          <h2>Application</h2>
          <dl>
            <div>
              <dt>Name</dt>
              <dd>{info?.name ?? "Company AI"}</dd>
            </div>
            <div>
              <dt>Version</dt>
              <dd>{info?.version ?? "Loading…"}</dd>
            </div>
            <div>
              <dt>Status</dt>
              <dd>{state === "connected" ? "Running" : "Awaiting backend"}</dd>
            </div>
          </dl>
        </article>
        <article className="card">
          <h2>POC development status</h2>
          <p>
            Phase 2 establishes the local React and FastAPI foundation, request correlation, safe
            errors, restricted CORS, and health checks.
          </p>
        </article>
        <article className="card">
          <h2>What comes next</h2>
          <p>
            Database, synthetic data, authentication, business workflows, and AI capabilities are
            intentionally deferred to their approved phases.
          </p>
        </article>
      </section>
    </main>
  );
}

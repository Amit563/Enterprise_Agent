export interface ApplicationInfo {
  name: string;
  version: string;
  status: "running";
}

export interface HealthResponse {
  status: "healthy";
}

export interface ReadinessResponse {
  status: "ready";
  checks: {
    application: "healthy";
  };
}

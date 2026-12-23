import { fetchJson } from "./client";
import type { ApplicationInfo, HealthResponse, ReadinessResponse } from "../types/api";

export const getApplicationInfo = () => fetchJson<ApplicationInfo>("/api/v1/info");
export const getLiveness = () => fetchJson<HealthResponse>("/health/live");
export const getReadiness = () => fetchJson<ReadinessResponse>("/health/ready");

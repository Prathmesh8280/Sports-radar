import type { Dashboard, Preferences, RefreshRun, SportId } from "./types";

// The browser talks to FastAPI directly (CORS is enabled there for localhost:3000).
// We avoid the Next.js proxy so a slow refresh is not cut off by a proxy timeout.
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, `Cannot reach the backend at ${API_BASE}. Is it running?`);
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  dashboard: (sport: SportId | null, competition: number | null = null, includeSample = false) => {
    const q = new URLSearchParams();
    if (sport) q.set("sport", sport);
    if (competition !== null) q.set("competition", String(competition));
    if (includeSample) q.set("include_sample", "true");
    const qs = q.toString();
    return request<Dashboard>(`/api/dashboard${qs ? `?${qs}` : ""}`);
  },
  refresh: () => request<RefreshRun>("/api/refresh", { method: "POST" }),
  getPreferences: () => request<Preferences>("/api/preferences"),
  savePreferences: (prefs: Preferences) =>
    request<Preferences>("/api/preferences", { method: "PUT", body: JSON.stringify(prefs) }),
};

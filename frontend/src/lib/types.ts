// Mirrors backend/app/api/schemas.py. Keep the two in sync.

export type SportId = "nba" | "nfl" | "mlb" | "cricket" | "f1" | "motogp" | "soccer" | "tennis";

export interface Assessment {
  personal: number;
  significance: number;
  total: number;
  level: "must-watch" | "high" | "medium" | "low";
  reasons: string[];
  limitations: string[];
  rules_version: string;
}

export interface Participant {
  name: string;
  role: string;
  score: string | null;
  position: number | null;
  is_winner: boolean | null;
}

export interface SportEvent {
  id: number;
  sport: SportId;
  sport_name: string;
  competition: string;
  name: string;
  stage: string | null;
  round_label: string | null;
  start_utc: string;
  end_utc: string | null;
  start_time_known: boolean;
  local_date: string;
  status: "scheduled" | "live" | "final" | "postponed" | "cancelled" | "tbd";
  venue: string | null;
  result_summary: string | null;
  participants: Participant[];
  is_mock: boolean;
  source_id: string;
  fetched_at: string | null;
  importance: Assessment;
  extra: Record<string, unknown>;
}

export interface NewsItem {
  id: number;
  title: string;
  summary: string | null;
  url: string;
  published_utc: string | null;
  sport: SportId | null;
  source_id: string;
  source_name: string;
  attribution: string | null;
  categories: string[];
  relevance: "favourite" | "followed";
  matched: string[];
  is_mock: boolean;
}

export interface Source {
  id: string;
  name: string;
  attribution: string | null;
  licence: string | null;
  url: string | null;
  is_mock: boolean;
  last_success_at: string | null;
  last_error: string | null;
}

export interface ProviderResult {
  source_id: string;
  source_name: string;
  status: "ok" | "partial" | "error" | "skipped";
  message: string | null;
  items_upserted: number;
  duration_ms: number;
}

export interface RefreshRun {
  id: number;
  started_at: string;
  finished_at: string | null;
  status: "running" | "ok" | "partial" | "failed";
  results: ProviderResult[];
}

export interface SportInfo {
  id: SportId;
  name: string;
  kind: string;
  followed: boolean;
  interest: number;
  data_mode: DataMode;
  provider_note: string;
  source_id: string | null;
  source_name: string | null;
  coverage: string | null;
  coverage_gap: string | null;
  last_success_at: string | null;
  last_error: string | null;
}

export type DataMode = "real" | "stale" | "unavailable" | "pending" | "sample" | "none";

export interface Competition {
  id: number;
  sport: SportId;
  name: string;
  events: number;
}

export interface Dashboard {
  generated_at: string;
  timezone: string;
  today_local: string;
  sport_filter: SportId | null;
  competition_filter: number | null;
  include_sample: boolean;
  sample_hidden: number;
  sports: SportInfo[];
  competitions: Competition[];
  today: SportEvent[];
  next_7_days: SportEvent[];
  later: SportEvent[];
  recent_results: SportEvent[];
  must_watch: SportEvent[];
  news: NewsItem[];
  sources: Source[];
  last_refresh: RefreshRun | null;
  refresh_running: boolean;
}

export interface Preferences {
  timezone: string;
  sports: { sport: SportId; followed: boolean; interest: number }[];
  favorite_teams: { sport: SportId; name: string; aliases: string[] }[];
  favorite_athletes: { sport: SportId; name: string; aliases: string[] }[];
  preferred_competitions: { sport: SportId; name: string }[];
}

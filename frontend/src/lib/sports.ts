import type { SportId } from "./types";

export const SPORT_META: Record<SportId, { label: string; emoji: string; accent: string }> = {
  nba: { label: "NBA", emoji: "🏀", accent: "from-orange-500/30 to-orange-500/0 border-orange-500/40" },
  nfl: { label: "NFL", emoji: "🏈", accent: "from-emerald-500/30 to-emerald-500/0 border-emerald-500/40" },
  mlb: { label: "MLB", emoji: "⚾", accent: "from-sky-500/30 to-sky-500/0 border-sky-500/40" },
  cricket: { label: "Cricket", emoji: "🏏", accent: "from-lime-500/30 to-lime-500/0 border-lime-500/40" },
  f1: { label: "F1", emoji: "🏎️", accent: "from-red-500/30 to-red-500/0 border-red-500/40" },
  motogp: { label: "MotoGP", emoji: "🏍️", accent: "from-violet-500/30 to-violet-500/0 border-violet-500/40" },
  soccer: { label: "Soccer", emoji: "⚽", accent: "from-teal-500/30 to-teal-500/0 border-teal-500/40" },
  tennis: { label: "Tennis", emoji: "🎾", accent: "from-yellow-500/30 to-yellow-500/0 border-yellow-500/40" },
};

export const ALL_SPORTS = Object.keys(SPORT_META) as SportId[];

export const LEVEL_STYLE: Record<string, string> = {
  "must-watch": "bg-gradient-to-r from-rose-500 to-amber-500 text-white",
  high: "bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40",
  medium: "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30",
  low: "bg-zinc-700/40 text-zinc-400 ring-1 ring-zinc-600/40",
};

export const LEVEL_LABEL: Record<string, string> = {
  "must-watch": "Must-watch",
  high: "High",
  medium: "Medium",
  low: "Low",
};

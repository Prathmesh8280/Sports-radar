import { SPORT_META } from "@/lib/sports";
import type { Competition, DataMode, SportId, SportInfo } from "@/lib/types";

export const MODE_STYLE: Record<DataMode, { dot: string; label: string; text: string }> = {
  real: { dot: "bg-emerald-400", label: "Real data", text: "text-emerald-300" },
  stale: { dot: "bg-amber-400", label: "Stale", text: "text-amber-300" },
  unavailable: { dot: "bg-red-500", label: "Unavailable", text: "text-red-300" },
  pending: { dot: "bg-sky-400", label: "Not refreshed yet", text: "text-sky-300" },
  sample: { dot: "bg-fuchsia-400", label: "Sample only", text: "text-fuchsia-300" },
  none: { dot: "bg-zinc-600", label: "No source", text: "text-zinc-400" },
};

const chip = (active: boolean, dim = false) =>
  `flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition ${
    active
      ? "bg-zinc-100 text-zinc-900"
      : `bg-zinc-900 ring-1 ring-zinc-800 hover:bg-zinc-800 ${dim ? "text-zinc-500" : "text-zinc-300"}`
  }`;

export function SportFilter({ sports, selected, onSelect }: {
  sports: SportInfo[];
  selected: SportId | null;
  onSelect: (s: SportId | null) => void;
}) {
  // Followed sports first; the rest stay reachable (e.g. soccer and MLB have real data
  // even if you don't follow them), shown dimmer.
  const ordered = [...sports.filter((s) => s.followed), ...sports.filter((s) => !s.followed)];
  return (
    <nav className="flex flex-wrap gap-2" aria-label="Filter by sport">
      <button className={chip(selected === null)} onClick={() => onSelect(null)}>
        All followed
      </button>
      {ordered.map((s) => (
        <button
          key={s.id}
          className={chip(selected === s.id, !s.followed)}
          onClick={() => onSelect(s.id)}
          title={`${MODE_STYLE[s.data_mode].label}: ${s.provider_note}${s.followed ? "" : " (not followed)"}`}
        >
          <span>{SPORT_META[s.id].emoji}</span>
          {SPORT_META[s.id].label}
          <span className={`h-1.5 w-1.5 rounded-full ${MODE_STYLE[s.data_mode].dot}`} />
        </button>
      ))}
    </nav>
  );
}

export function CompetitionFilter({ competitions, selected, onSelect }: {
  competitions: Competition[];
  selected: number | null;
  onSelect: (id: number | null) => void;
}) {
  if (competitions.length < 2 && selected === null) return null;
  const small = (active: boolean) =>
    `rounded-full px-2.5 py-1 text-xs transition ${
      active ? "bg-sky-500 text-white" : "bg-zinc-900 text-zinc-400 ring-1 ring-zinc-800 hover:bg-zinc-800"
    }`;
  return (
    <nav className="flex flex-wrap gap-1.5" aria-label="Filter by competition">
      <button className={small(selected === null)} onClick={() => onSelect(null)}>
        All competitions
      </button>
      {competitions.map((c) => (
        <button key={c.id} className={small(selected === c.id)} onClick={() => onSelect(c.id)}>
          {c.name} <span className="opacity-60">{c.events}</span>
        </button>
      ))}
    </nav>
  );
}

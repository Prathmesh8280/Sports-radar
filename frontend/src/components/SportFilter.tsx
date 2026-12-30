import { SPORT_META } from "@/lib/sports";
import type { SportId, SportInfo } from "@/lib/types";

const MODE_DOT: Record<string, string> = {
  real: "bg-emerald-400",
  sample: "bg-fuchsia-400",
  none: "bg-zinc-600",
};

export function SportFilter({ sports, selected, onSelect }: {
  sports: SportInfo[];
  selected: SportId | null;
  onSelect: (s: SportId | null) => void;
}) {
  const followed = sports.filter((s) => s.followed);
  const chip = (active: boolean) =>
    `flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm transition ${
      active ? "bg-zinc-100 text-zinc-900" : "bg-zinc-900 text-zinc-300 ring-1 ring-zinc-800 hover:bg-zinc-800"
    }`;
  return (
    <nav className="flex flex-wrap gap-2" aria-label="Filter by sport">
      <button className={chip(selected === null)} onClick={() => onSelect(null)}>
        All followed
      </button>
      {followed.map((s) => (
        <button
          key={s.id}
          className={chip(selected === s.id)}
          onClick={() => onSelect(s.id)}
          title={`${s.data_mode === "real" ? "Real data" : s.data_mode === "sample" ? "Sample data" : "No data"}: ${s.provider_note}`}
        >
          <span>{SPORT_META[s.id].emoji}</span>
          {SPORT_META[s.id].label}
          <span className={`h-1.5 w-1.5 rounded-full ${MODE_DOT[s.data_mode]}`} />
        </button>
      ))}
    </nav>
  );
}

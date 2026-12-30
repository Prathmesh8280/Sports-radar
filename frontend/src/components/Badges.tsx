import { LEVEL_LABEL, LEVEL_STYLE } from "@/lib/sports";

export function ImportanceBadge({ level, total }: { level: string; total?: number }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${LEVEL_STYLE[level]}`}>
      {LEVEL_LABEL[level] ?? level}
      {total !== undefined && <span className="opacity-70">{total}</span>}
    </span>
  );
}

export function SampleBadge() {
  return (
    <span
      title="Sample data generated locally: not a real fixture"
      className="rounded-full border border-dashed border-fuchsia-400/60 bg-fuchsia-500/10 px-2 py-0.5 text-[10px] font-bold tracking-wider text-fuchsia-300"
    >
      SAMPLE
    </span>
  );
}

const STATUS_STYLE: Record<string, string> = {
  live: "bg-red-500/20 text-red-300 ring-1 ring-red-500/40",
  final: "bg-zinc-700/50 text-zinc-300",
  postponed: "bg-orange-500/20 text-orange-300",
  cancelled: "bg-zinc-700/50 text-zinc-400 line-through",
  tbd: "bg-zinc-700/50 text-zinc-300",
};

const STATUS_LABEL: Record<string, string> = { live: "● In progress", tbd: "Result pending" };

export function StatusBadge({ status }: { status: string }) {
  if (status === "scheduled") return null;
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${STATUS_STYLE[status] ?? ""}`}>
      {STATUS_LABEL[status] ?? status}
    </span>
  );
}

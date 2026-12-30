import { timeAgo } from "@/lib/time";
import type { RefreshRun } from "@/lib/types";

const DOT: Record<string, string> = { ok: "text-emerald-400", error: "text-red-400", skipped: "text-zinc-500" };

export function RefreshStatus({ run }: { run: RefreshRun | null }) {
  if (!run) {
    return <p className="text-sm text-zinc-400">No refresh yet. Press <b>Refresh</b> to fetch data.</p>;
  }
  const errors = run.results.filter((r) => r.status === "error").length;
  return (
    <details className="text-sm text-zinc-400">
      <summary className="cursor-pointer select-none">
        Last refresh {timeAgo(run.finished_at ?? run.started_at)} ·{" "}
        <span className={run.status === "ok" ? "text-emerald-400" : run.status === "partial" ? "text-amber-400" : "text-red-400"}>
          {run.status}
        </span>
        {errors > 0 && <span className="text-red-400"> ({errors} source error{errors > 1 ? "s" : ""})</span>}
      </summary>
      <ul className="mt-2 grid gap-1 sm:grid-cols-2">
        {run.results.map((r) => (
          <li key={r.source_id} className="text-xs">
            <span className={DOT[r.status]}>●</span> {r.source_name}: {r.status}
            {r.items_upserted > 0 && ` (${r.items_upserted})`}
            {r.message && <span className="text-zinc-500"> · {r.message}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}

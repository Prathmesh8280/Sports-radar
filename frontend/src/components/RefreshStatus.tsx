import { timeAgo } from "@/lib/time";
import type { RefreshRun } from "@/lib/types";

const DOT: Record<string, string> = {
  ok: "text-emerald-400",
  partial: "text-amber-400",
  error: "text-red-400",
  skipped: "text-zinc-500",
};

export function RefreshStatus({ run }: { run: RefreshRun | null }) {
  if (!run) {
    return <p className="text-sm text-zinc-400">No refresh yet. Press <b>Refresh</b> to fetch data.</p>;
  }
  const failed = run.results.filter((r) => r.status === "error");
  const partial = run.results.filter((r) => r.status === "partial");
  return (
    <div className="space-y-2">
      {/* Failures are shown openly, not hidden in the expandable list. */}
      {failed.length > 0 && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          <p className="font-semibold">
            {failed.length} source{failed.length > 1 ? "s" : ""} failed in the last refresh. Their previously
            saved data is still shown and marked stale.
          </p>
          <ul className="mt-1 space-y-0.5 text-xs text-red-200/90">
            {failed.map((r) => (
              <li key={r.source_id}>
                <b>{r.source_name}</b>: {r.message ?? "unknown error"}
              </li>
            ))}
          </ul>
        </div>
      )}
      {partial.length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
          {partial.map((r) => (
            <p key={r.source_id}>
              <b>{r.source_name}</b> partly refreshed: {r.message}
            </p>
          ))}
        </div>
      )}
      <details className="text-sm text-zinc-400">
        <summary className="cursor-pointer select-none">
          Last refresh {timeAgo(run.finished_at ?? run.started_at)} ·{" "}
          <span className={run.status === "ok" ? "text-emerald-400" : run.status === "partial" ? "text-amber-400" : "text-red-400"}>
            {run.status}
          </span>
          <span className="text-zinc-500"> · show every source</span>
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
    </div>
  );
}

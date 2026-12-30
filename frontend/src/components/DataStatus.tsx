import { SPORT_META } from "@/lib/sports";
import { timeAgo } from "@/lib/time";
import type { Source, SportInfo } from "@/lib/types";
import { MODE_STYLE } from "./SportFilter";

/** Per-sport answer to "is this real, and how fresh is it?" */
export function DataStatus({ sports, sources }: { sports: SportInfo[]; sources: Source[] }) {
  const attributions = sources.filter((s) => s.last_success_at && !s.is_mock);
  return (
    <section className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-4 text-xs text-zinc-400">
      <h3 className="mb-2 text-sm font-semibold text-zinc-300">Data status</h3>
      <ul className="space-y-2">
        {sports.map((s) => {
          const mode = MODE_STYLE[s.data_mode];
          return (
            <li key={s.id}>
              <div className="flex items-center gap-1.5">
                <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${mode.dot}`} />
                <span className="text-zinc-200">
                  {SPORT_META[s.id].emoji} {s.name}
                </span>
                <span className={`ml-auto ${mode.text}`}>{mode.label}</span>
              </div>
              <p className="ml-3 text-zinc-500">
                {s.source_name ? (
                  <>
                    {s.source_name}
                    {s.last_success_at && <> · last success {timeAgo(s.last_success_at)}</>}
                  </>
                ) : (
                  s.provider_note
                )}
              </p>
              {s.coverage && <p className="ml-3 text-zinc-600">{s.coverage}</p>}
              {s.data_mode !== "real" && s.source_name && <p className="ml-3 text-amber-300/80">{s.provider_note}</p>}
              {s.data_mode === "real" && s.last_error && (
                <p className="ml-3 text-amber-300/80">⚠ {s.last_error}</p>
              )}
              {s.coverage_gap && <p className="ml-3 text-amber-300/70">⚠ {s.coverage_gap}</p>}
            </li>
          );
        })}
      </ul>
      {attributions.length > 0 && (
        <>
          <h4 className="mb-1 mt-4 font-semibold text-zinc-400">Attribution</h4>
          <ul className="space-y-0.5 text-zinc-500">
            {attributions.map((s) => (
              <li key={s.id}>
                {s.url ? (
                  <a href={s.url} target="_blank" rel="noreferrer" className="hover:text-zinc-300">
                    {s.attribution ?? s.name}
                  </a>
                ) : (
                  (s.attribution ?? s.name)
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

import { SPORT_META } from "@/lib/sports";
import { formatDateTime, timeAgo } from "@/lib/time";
import type { SportEvent } from "@/lib/types";
import { ImportanceBadge, SampleBadge, StatusBadge } from "./Badges";

function headline(e: SportEvent): string {
  const home = e.participants.find((p) => p.role === "home");
  const away = e.participants.find((p) => p.role === "away");
  // US leagues list the visitor first ("away @ home"); soccer and cricket list the home side first.
  if (home && away) return ["soccer", "cricket"].includes(e.sport) ? `${home.name} v ${away.name}` : `${away.name} @ ${home.name}`;
  const sides = e.participants.filter((p) => p.role === "side");
  if (sides.length === 2) return `${sides[0].name} v ${sides[1].name}`;
  return e.name.replace(" (sample)", "");
}

// The most specific reason: favourites and sport-specific stakes beat "You follow X".
function keyReason(e: SportEvent): string {
  const reasons = e.importance.reasons;
  return reasons.find((r) => r.includes("favourite")) ?? reasons.find((r) => !r.startsWith("You follow")) ?? reasons[0] ?? "";
}

export function EventCard({ event, timeZone, sourceName, featured = false }: {
  event: SportEvent;
  timeZone: string;
  sourceName: string;
  featured?: boolean;
}) {
  const meta = SPORT_META[event.sport];
  const imp = event.importance;
  return (
    <article
      className={`group relative overflow-hidden rounded-2xl border bg-zinc-900/70 bg-gradient-to-br p-4 shadow-lg shadow-black/20 transition hover:bg-zinc-900 ${meta.accent} ${
        event.is_mock ? "border-dashed" : ""
      } ${featured ? "min-h-44" : ""}`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 text-xs text-zinc-400">
          <span className="mr-1">{meta.emoji}</span>
          <span className="font-semibold text-zinc-200">{meta.label}</span>
          <span className="mx-1 text-zinc-600">·</span>
          <span className="truncate">{event.competition}</span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {event.is_mock && <SampleBadge />}
          <StatusBadge status={event.status} />
          <ImportanceBadge level={imp.level} total={featured ? imp.total : undefined} />
        </div>
      </div>

      <h3 className={`mt-2 font-semibold leading-snug text-zinc-50 ${featured ? "text-lg" : "text-base"}`}>
        {headline(event)}
      </h3>
      <p className="mt-0.5 text-xs text-zinc-400">
        {[event.stage, event.round_label !== event.stage ? event.round_label : null, event.venue]
          .filter(Boolean)
          .join(" · ")}
      </p>

      <p className="mt-2 text-sm font-medium text-zinc-200">
        🕒 {formatDateTime(event.start_utc, timeZone, event.start_time_known)}
        {event.end_utc && event.extra?.format === "Test" && (
          <span className="text-zinc-400"> → {formatDateTime(event.end_utc, timeZone, false).split(" · ")[0]}</span>
        )}
      </p>
      {event.result_summary && <p className="mt-1 text-sm text-emerald-300">{event.result_summary}</p>}

      <p className="mt-2 text-sm text-zinc-300">
        <span className="text-zinc-500">Why: </span>
        {keyReason(event)}
      </p>

      <details className="mt-2 text-xs text-zinc-400">
        <summary className="cursor-pointer select-none text-zinc-500 hover:text-zinc-300">
          Personal {imp.personal} · Significance {imp.significance} · Score {imp.total}
        </summary>
        <ul className="mt-2 space-y-1">
          {imp.reasons.map((r) => (
            <li key={r}>✓ {r}</li>
          ))}
          {imp.limitations.map((l) => (
            <li key={l} className="text-amber-300/80">⚠ {l}</li>
          ))}
        </ul>
        <p className="mt-2 text-zinc-500">
          Source: {sourceName} · updated {timeAgo(event.fetched_at)} · rules {imp.rules_version}
        </p>
      </details>
    </article>
  );
}

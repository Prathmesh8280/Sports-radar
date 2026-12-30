import { SPORT_META } from "@/lib/sports";
import { timeAgo } from "@/lib/time";
import type { NewsItem } from "@/lib/types";
import { SampleBadge } from "./Badges";

export function NewsList({ items, emptyText }: { items: NewsItem[]; emptyText?: string }) {
  if (items.length === 0) {
    return <p className="text-sm text-zinc-500">{emptyText ?? "No news yet. Press Refresh to load headlines from the RSS feeds."}</p>;
  }
  return (
    <ul className="divide-y divide-zinc-800/80">
      {items.map((n) => (
        <li key={n.id} className="py-3">
          <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-500">
            {n.sport && <span>{SPORT_META[n.sport]?.emoji}</span>}
            <span className="font-medium text-zinc-400">{n.source_name.replace(" (RSS)", "")}</span>
            <span>· {timeAgo(n.published_utc)}</span>
            {n.relevance === "favourite" && (
              <span className="rounded-full bg-amber-500/15 px-1.5 text-amber-300">★ {n.matched.join(", ")}</span>
            )}
            {n.categories.slice(0, 2).map((c) => (
              <span key={c} className="rounded-full bg-zinc-800 px-1.5 text-zinc-300">{c}</span>
            ))}
            {n.is_mock && <SampleBadge />}
          </div>
          <a
            href={n.url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-1 block text-sm font-medium leading-snug text-zinc-100 hover:text-sky-300"
          >
            {n.title}
          </a>
          {n.summary && <p className="mt-0.5 line-clamp-2 text-xs text-zinc-400">{n.summary}</p>}
        </li>
      ))}
    </ul>
  );
}

"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { timeAgo, tzLabel } from "@/lib/time";
import type { Dashboard as DashboardData, SportEvent, SportId } from "@/lib/types";
import { DataStatus } from "./DataStatus";
import { EventCard } from "./EventCard";
import { NewsList } from "./NewsList";
import { RefreshStatus } from "./RefreshStatus";
import { CompetitionFilter, MODE_STYLE, SportFilter } from "./SportFilter";

function Section({ title, subtitle, events, data, empty }: {
  title: string;
  subtitle?: string;
  events: SportEvent[];
  data: DashboardData;
  empty: string;
}) {
  const sourceName = (id: string) => data.sources.find((s) => s.id === id)?.name ?? id;
  return (
    <section>
      <div className="mb-3 flex items-baseline gap-3">
        <h2 className="text-lg font-semibold text-zinc-100">{title}</h2>
        {subtitle && <span className="text-xs text-zinc-500">{subtitle}</span>}
        <span className="ml-auto text-xs text-zinc-500">{events.length}</span>
      </div>
      {events.length === 0 ? (
        <p className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-sm text-zinc-500">{empty}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {events.map((e) => (
            <EventCard key={e.id} event={e} timeZone={data.timezone} sourceName={sourceName(e.source_id)} />
          ))}
        </div>
      )}
    </section>
  );
}

export function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [sport, setSport] = useState<SportId | null>(null);
  const [competition, setCompetition] = useState<number | null>(null);
  // Sample data is opt-in: the default view only ever shows real fixtures.
  const [includeSample, setIncludeSample] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  // Each load gets a sequence number; only the newest one may update the screen.
  // Without this, a slow earlier response (e.g. "All followed") can arrive after a
  // later one (e.g. "Soccer") and overwrite it while the Soccer chip stays selected.
  const latestRequest = useRef(0);

  // Page load reads only the local database through the backend: no external calls.
  const load = useCallback(async (s: SportId | null, c: number | null, sample: boolean) => {
    const id = ++latestRequest.current;
    try {
      const result = await api.dashboard(s, c, sample);
      if (id !== latestRequest.current) return; // a newer request superseded this one
      setData(result);
      setError(null);
    } catch (e) {
      if (id !== latestRequest.current) return;
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    // Fetch-on-mount and on filter change; the result lands in state asynchronously.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load(sport, competition, includeSample);
  }, [sport, competition, includeSample, load]);

  function selectSport(s: SportId | null) {
    setCompetition(null); // a competition belongs to one sport
    setSport(s);
  }

  async function refresh() {
    setRefreshing(true);
    setError(null);
    try {
      await api.refresh();
    } catch (e) {
      setError(e instanceof ApiError && e.status === 409 ? "A refresh is already running." : String((e as Error).message));
    } finally {
      await load(sport, competition, includeSample);
      setRefreshing(false);
    }
  }

  const selectedInfo = data?.sports.find((s) => s.id === sport);
  const nothingForSport =
    data && sport && [data.today, data.next_7_days, data.later, data.recent_results].every((b) => b.length === 0);
  // Followed sports whose data is not trustworthy right now, so the user isn't misled by an empty or old list.
  const problemSports = data?.sports.filter((s) => s.followed && ["stale", "unavailable", "sample", "none"].includes(s.data_mode)) ?? [];
  const sourceName = (id: string) => data?.sources.find((s) => s.id === id)?.name ?? id;

  return (
    <div className="mx-auto w-full max-w-7xl px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-50">
            <span className="mr-2">📡</span>Sports Radar
          </h1>
          <p className="text-sm text-zinc-400">
            What&apos;s coming up, what matters to you, and what changed
            {data && <> · times in {tzLabel(data.timezone)}</>}
          </p>
        </div>
        <div className="ml-auto flex items-center gap-3">
          {data?.last_refresh && (
            <span className="hidden text-xs text-zinc-500 sm:inline">
              Updated {timeAgo(data.last_refresh.finished_at ?? data.last_refresh.started_at)}
            </span>
          )}
          <Link href="/preferences" className="rounded-xl px-3 py-2 text-sm text-zinc-300 ring-1 ring-zinc-700 hover:bg-zinc-800">
            ⚙ Preferences
          </Link>
          <button
            onClick={refresh}
            disabled={refreshing || data?.refresh_running}
            className="rounded-xl bg-sky-500 px-4 py-2 text-sm font-semibold text-white shadow-lg shadow-sky-500/20 transition hover:bg-sky-400 disabled:cursor-wait disabled:opacity-60"
          >
            {refreshing ? "Refreshing…" : "↻ Refresh"}
          </button>
        </div>
      </header>

      {error && (
        <div className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>
      )}

      {data && (
        <>
          <div className="mt-5 space-y-3">
            <SportFilter sports={data.sports} selected={sport} onSelect={selectSport} />
            {sport && (
              <CompetitionFilter competitions={data.competitions} selected={competition} onSelect={setCompetition} />
            )}
            <RefreshStatus run={data.last_refresh} />
            {selectedInfo && (
              <p className="text-xs text-zinc-400">
                <span className={MODE_STYLE[selectedInfo.data_mode].text}>{MODE_STYLE[selectedInfo.data_mode].label}</span>
                {" · "}
                {selectedInfo.provider_note}
                {selectedInfo.coverage && <> · {selectedInfo.coverage}</>}
                {selectedInfo.coverage_gap && <span className="text-amber-300/80"> · ⚠ {selectedInfo.coverage_gap}</span>}
              </p>
            )}
            {!sport && problemSports.length > 0 && (
              <p className="text-xs text-amber-300/80">
                ⚠ No current real data for:{" "}
                {problemSports.map((s) => `${s.name} (${MODE_STYLE[s.data_mode].label.toLowerCase()})`).join(", ")}.
                See Data status for details.
              </p>
            )}
            {nothingForSport && selectedInfo && (
              <p className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-3 text-sm text-zinc-300">
                No {selectedInfo.name} events found. {selectedInfo.provider_note}.
                {selectedInfo.data_mode === "real" &&
                  " The source has nothing scheduled yet, for example between seasons before the next calendar is published."}
              </p>
            )}
            <label className="flex w-fit cursor-pointer items-center gap-2 text-xs text-zinc-400">
              <input
                type="checkbox"
                checked={includeSample}
                onChange={(e) => setIncludeSample(e.target.checked)}
                className="accent-fuchsia-500"
              />
              Show sample data (clearly labelled, not real fixtures)
              {!includeSample && data.sample_hidden > 0 && (
                <span className="text-fuchsia-300/80">· {data.sample_hidden} sample event(s) hidden</span>
              )}
            </label>
          </div>

          <div className="mt-6 grid gap-8 lg:grid-cols-[1fr_22rem]">
            <main className="min-w-0 space-y-8">
              <section>
                <h2 className="mb-3 text-lg font-semibold text-zinc-100">⭐ Must-watch</h2>
                {data.must_watch.length === 0 ? (
                  <p className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 text-sm text-zinc-500">
                    Nothing stands out in the next two weeks for your preferences.
                  </p>
                ) : (
                  <div className="grid gap-3 md:grid-cols-2">
                    {data.must_watch.map((e) => (
                      <EventCard key={e.id} event={e} timeZone={data.timezone} sourceName={sourceName(e.source_id)} featured />
                    ))}
                  </div>
                )}
              </section>
              <Section title="Today" subtitle={data.today_local} events={data.today} data={data} empty="No events today." />
              <Section title="Next 7 days" events={data.next_7_days} data={data} empty="Nothing scheduled in the next week." />
              <Section
                title="Later"
                subtitle="up to 60 days, plus the next event of any sport that is between seasons"
                events={data.later}
                data={data}
                empty="No later events published yet."
              />
              <Section title="Recent results" subtitle="last 3 days" events={data.recent_results} data={data} empty="No recent results." />
            </main>

            <aside className="space-y-6">
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4">
                <h2 className="mb-1 text-lg font-semibold text-zinc-100">📰 What changed</h2>
                <p className="mb-2 text-xs text-zinc-500">Headlines from RSS feeds · ★ mentions your favourites</p>
                <NewsList
                  items={data.news}
                  emptyText={
                    sport && !data.sources.some((s) => s.id.startsWith("rss-") && s.id.endsWith(`-${sport}`))
                      ? `No permitted news feed is configured for ${selectedInfo?.name ?? sport} yet.`
                      : undefined
                  }
                />
              </section>
              <DataStatus sports={data.sports} sources={data.sources} />
            </aside>
          </div>
        </>
      )}

      {!data && !error && <p className="mt-10 text-center text-zinc-500">Loading…</p>}
    </div>
  );
}

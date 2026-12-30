"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { api, ApiError } from "@/lib/api";
import { timeAgo, tzLabel } from "@/lib/time";
import type { Dashboard as DashboardData, SportEvent, SportId } from "@/lib/types";
import { EventCard } from "./EventCard";
import { NewsList } from "./NewsList";
import { RefreshStatus } from "./RefreshStatus";
import { SportFilter } from "./SportFilter";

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
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  // Page load reads only the local database through the backend: no external calls.
  const load = useCallback(async (s: SportId | null) => {
    try {
      setData(await api.dashboard(s));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    // Fetch-on-mount and on filter change; the result lands in state asynchronously.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void load(sport);
  }, [sport, load]);

  async function refresh() {
    setRefreshing(true);
    setError(null);
    try {
      await api.refresh();
    } catch (e) {
      setError(e instanceof ApiError && e.status === 409 ? "A refresh is already running." : String((e as Error).message));
    } finally {
      await load(sport);
      setRefreshing(false);
    }
  }

  const mockSports = data?.sports.filter((s) => s.followed && s.data_mode === "sample") ?? [];
  const selectedInfo = data?.sports.find((s) => s.id === sport);
  const nothingForSport =
    data && sport && [data.today, data.next_7_days, data.later, data.recent_results].every((b) => b.length === 0);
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
            <SportFilter sports={data.sports} selected={sport} onSelect={setSport} />
            <RefreshStatus run={data.last_refresh} />
            {nothingForSport && selectedInfo && (
              <p className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-3 text-sm text-zinc-300">
                No {selectedInfo.name} events in the window (past 3 days to next 60 days). {selectedInfo.provider_note}.
                {selectedInfo.data_mode === "real" &&
                  " The source has nothing scheduled yet, for example between seasons before the next calendar is published."}
              </p>
            )}
            {mockSports.length > 0 && (
              <p className="text-xs text-fuchsia-300/80">
                Sample data (not real fixtures) is shown for: {mockSports.map((s) => s.name).join(", ")}. Hover a sport chip for why.
              </p>
            )}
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
              <Section title="Later" subtitle="up to 60 days" events={data.later} data={data} empty="No later events published yet." />
              <Section title="Recent results" subtitle="last 3 days" events={data.recent_results} data={data} empty="No recent results." />
            </main>

            <aside className="space-y-6">
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4">
                <h2 className="mb-1 text-lg font-semibold text-zinc-100">📰 What changed</h2>
                <p className="mb-2 text-xs text-zinc-500">Headlines from RSS feeds · ★ mentions your favourites</p>
                <NewsList items={data.news} />
              </section>
              <section className="rounded-2xl border border-zinc-800 bg-zinc-900/30 p-4 text-xs text-zinc-500">
                <h3 className="mb-2 font-semibold text-zinc-400">Data sources</h3>
                <ul className="space-y-1">
                  {data.sources
                    .filter((s) => s.last_success_at || s.is_mock)
                    .map((s) => (
                      <li key={s.id}>
                        {s.attribution ?? s.name}
                        {s.last_success_at && <span className="text-zinc-600"> · {timeAgo(s.last_success_at)}</span>}
                      </li>
                    ))}
                </ul>
              </section>
            </aside>
          </div>
        </>
      )}

      {!data && !error && <p className="mt-10 text-center text-zinc-500">Loading…</p>}
    </div>
  );
}

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { ALL_SPORTS, SPORT_META } from "@/lib/sports";
import type { Preferences, SportId } from "@/lib/types";

const TIMEZONES = ["Asia/Tokyo", "Asia/Kolkata", "Europe/London", "America/New_York", "America/Los_Angeles", "UTC"];

type ListKey = "favorite_teams" | "favorite_athletes" | "preferred_competitions";

function NameList({ title, hint, items, onAdd, onRemove, withAliases = true }: {
  title: string;
  hint: string;
  withAliases?: boolean;
  items: { sport: SportId; name: string; aliases?: string[] }[];
  onAdd: (sport: SportId, name: string, aliases: string[]) => void;
  onRemove: (index: number) => void;
}) {
  const [sport, setSport] = useState<SportId>("nba");
  const [name, setName] = useState("");
  const [aliases, setAliases] = useState("");
  return (
    <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4">
      <h2 className="font-semibold text-zinc-100">{title}</h2>
      <p className="mb-3 text-xs text-zinc-500">{hint}</p>
      <ul className="mb-3 flex flex-wrap gap-2">
        {items.length === 0 && <li className="text-sm text-zinc-500">None yet.</li>}
        {items.map((it, i) => (
          <li key={`${it.sport}-${it.name}`} className="flex items-center gap-2 rounded-full bg-zinc-800 py-1 pl-3 pr-1 text-sm text-zinc-200">
            {SPORT_META[it.sport].emoji} {it.name}
            {it.aliases && it.aliases.length > 0 && <span className="text-xs text-zinc-500">({it.aliases.join(", ")})</span>}
            <button onClick={() => onRemove(i)} className="rounded-full px-2 text-zinc-400 hover:bg-zinc-700 hover:text-white" aria-label={`Remove ${it.name}`}>
              ×
            </button>
          </li>
        ))}
      </ul>
      <form
        className="flex flex-wrap gap-2"
        onSubmit={(ev) => {
          ev.preventDefault();
          if (!name.trim()) return;
          onAdd(sport, name.trim(), aliases.split(",").map((a) => a.trim()).filter(Boolean));
          setName("");
          setAliases("");
        }}
      >
        <select value={sport} onChange={(e) => setSport(e.target.value as SportId)} className="rounded-lg bg-zinc-800 px-2 py-1.5 text-sm">
          {ALL_SPORTS.map((s) => <option key={s} value={s}>{SPORT_META[s].label}</option>)}
        </select>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Name" className="min-w-40 flex-1 rounded-lg bg-zinc-800 px-3 py-1.5 text-sm" />
        {withAliases && (
          <input value={aliases} onChange={(e) => setAliases(e.target.value)} placeholder="Aliases (comma separated, optional)" className="min-w-40 flex-1 rounded-lg bg-zinc-800 px-3 py-1.5 text-sm" />
        )}
        <button className="rounded-lg bg-zinc-700 px-3 py-1.5 text-sm hover:bg-zinc-600">Add</button>
      </form>
    </section>
  );
}

export function PreferencesEditor() {
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  useEffect(() => {
    api.getPreferences().then(setPrefs).catch((e) => setStatus(String(e.message)));
  }, []);

  if (!prefs) return <p className="p-10 text-center text-zinc-500">{status ?? "Loading…"}</p>;

  const update = (next: Preferences) => {
    setPrefs(next);
    setStatus(null);
  };
  const sportPref = (s: SportId) => prefs.sports.find((p) => p.sport === s) ?? { sport: s, followed: false, interest: 3 };
  const setSportPref = (s: SportId, patch: Partial<{ followed: boolean; interest: number }>) =>
    update({ ...prefs, sports: [...prefs.sports.filter((p) => p.sport !== s), { ...sportPref(s), ...patch }] });
  const addTo = (key: ListKey) => (sport: SportId, name: string, aliases: string[]) =>
    update({ ...prefs, [key]: [...prefs[key], key === "preferred_competitions" ? { sport, name } : { sport, name, aliases }] });
  const removeFrom = (key: ListKey) => (i: number) =>
    update({ ...prefs, [key]: prefs[key].filter((_, idx) => idx !== i) });

  async function save() {
    try {
      setPrefs(await api.savePreferences(prefs!));
      setStatus("Saved. The dashboard re-ranks instantly; no refresh needed.");
    } catch (e) {
      setStatus(`Could not save: ${(e as Error).message}`);
    }
  }

  return (
    <div className="mx-auto w-full max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <header className="flex items-center gap-3">
        <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">← Dashboard</Link>
        <h1 className="text-2xl font-bold text-zinc-50">Preferences</h1>
        <button onClick={save} className="ml-auto rounded-xl bg-sky-500 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-400">
          Save
        </button>
      </header>
      {status && <p className="rounded-xl bg-zinc-800/80 p-3 text-sm text-zinc-200">{status}</p>}

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="font-semibold text-zinc-100">Time zone</h2>
        <select value={prefs.timezone} onChange={(e) => update({ ...prefs, timezone: e.target.value })} className="mt-2 rounded-lg bg-zinc-800 px-3 py-1.5 text-sm">
          {[...new Set([prefs.timezone, ...TIMEZONES])].map((tz) => <option key={tz}>{tz}</option>)}
        </select>
      </section>

      <section className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-4">
        <h2 className="font-semibold text-zinc-100">Sports</h2>
        <p className="mb-3 text-xs text-zinc-500">Followed sports appear on the dashboard. Interest (1–5) feeds the personal-relevance score.</p>
        <div className="grid gap-2 sm:grid-cols-2">
          {ALL_SPORTS.map((s) => {
            const p = sportPref(s);
            return (
              <div key={s} className="flex items-center gap-3 rounded-xl bg-zinc-800/50 px-3 py-2">
                <label className="flex flex-1 items-center gap-2 text-sm text-zinc-200">
                  <input type="checkbox" checked={p.followed} onChange={(e) => setSportPref(s, { followed: e.target.checked })} />
                  {SPORT_META[s].emoji} {SPORT_META[s].label}
                </label>
                <input type="range" min={1} max={5} value={p.interest} disabled={!p.followed}
                  onChange={(e) => setSportPref(s, { interest: Number(e.target.value) })} aria-label={`${s} interest`} />
                <span className="w-4 text-xs text-zinc-400">{p.interest}</span>
              </div>
            );
          })}
        </div>
      </section>

      <NameList title="Favourite teams" hint="Matched by name or alias against teams and news, within the chosen sport."
        items={prefs.favorite_teams} onAdd={addTo("favorite_teams")} onRemove={removeFrom("favorite_teams")} />
      <NameList title="Favourite athletes" hint="Drivers, riders, players. Matched by name or alias."
        items={prefs.favorite_athletes} onAdd={addTo("favorite_athletes")} onRemove={removeFrom("favorite_athletes")} />
      <NameList title="Preferred competitions" hint="Matched when the competition name contains this text."
        items={prefs.preferred_competitions} onAdd={addTo("preferred_competitions")} onRemove={removeFrom("preferred_competitions")}
        withAliases={false} />
    </div>
  );
}

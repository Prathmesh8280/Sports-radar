// All API timestamps are UTC ISO strings ending in "Z".
// We format them in the user's preferred time zone with the built-in Intl API.

const TZ_LABELS: Record<string, string> = { "Asia/Tokyo": "JST" };

export function tzLabel(timeZone: string): string {
  if (TZ_LABELS[timeZone]) return TZ_LABELS[timeZone];
  const part = new Intl.DateTimeFormat("en-US", { timeZone, timeZoneName: "short" })
    .formatToParts(new Date())
    .find((p) => p.type === "timeZoneName");
  return part?.value ?? timeZone;
}

export function formatDay(isoUtc: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone,
    weekday: "short",
    day: "numeric",
    month: "short",
  }).format(new Date(isoUtc));
}

export function formatTime(isoUtc: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(isoUtc));
}

export function formatDateTime(isoUtc: string, timeZone: string, timeKnown = true): string {
  const day = formatDay(isoUtc, timeZone);
  return timeKnown ? `${day} · ${formatTime(isoUtc, timeZone)} ${tzLabel(timeZone)}` : `${day} · Time TBC`;
}

export function timeAgo(isoUtc: string | null, now: Date = new Date()): string {
  if (!isoUtc) return "never";
  const seconds = Math.round((now.getTime() - new Date(isoUtc).getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 48) return `${hours} h ago`;
  return `${Math.round(hours / 24)} days ago`;
}

// Every time in the app is shown in India time, whatever the phone is set to.
const TZ = "Asia/Kolkata";
const dayKey = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit" });
const clock = new Intl.DateTimeFormat("en-IN", { timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: true });
const dayName = new Intl.DateTimeFormat("en-IN", { timeZone: TZ, weekday: "short", day: "numeric", month: "short" });

export const istDate = (d: Date | string): string => dayKey.format(new Date(d)); // YYYY-MM-DD
export const fmtTime = (d: string): string => clock.format(new Date(d)).replace(" ", "\u00a0").toLowerCase();

export function fmtDay(d: string): string {
  const key = istDate(d);
  if (key === istDate(new Date())) return "Today";
  if (key === istDate(new Date(Date.now() + 86400000))) return "Tomorrow";
  return dayName.format(new Date(d));
}

export const toISO = (date: string, time: string): string => `${date}T${time}:00+05:30`;

/** Next half hour from now in India time, as HH:MM, plus an offset in minutes. */
export function roundedTime(offsetMin = 0): string {
  const t = new Date(Date.now() + offsetMin * 60000);
  const parts = new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: false }).format(t);
  const [h, m] = parts.split(":").map(Number);
  const total = Math.min(Math.ceil((h * 60 + m) / 30) * 30, 23 * 60 + 30);
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

export function ago(d: string): string {
  const mins = Math.round((Date.now() - new Date(d).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  if (mins < 1440) return `${Math.round(mins / 60)} h ago`;
  return `${Math.round(mins / 1440)} d ago`;
}

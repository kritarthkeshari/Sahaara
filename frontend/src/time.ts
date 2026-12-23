// Times and dates as the app shows them. Everything is in India time, where the parents
// are, whatever the clock of the computer says.

const INDIA = "Asia/Kolkata";

// "08:00"
export function doseTime(iso: string, timeZone = INDIA): string {
  return new Date(iso).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone });
}

// "22:20" for something from today, "19 Dec, 22:20" for something older.
export function whenText(iso: string, now: Date = new Date()): string {
  const day = (d: Date) => d.toLocaleDateString("en-GB", { timeZone: INDIA, day: "numeric", month: "short" });
  const at = new Date(iso);
  return day(at) === day(now) ? doseTime(iso) : `${day(at)}, ${doseTime(iso)}`;
}

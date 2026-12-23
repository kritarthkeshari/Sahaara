import type { HistoryEntry, HistoryKind, HistoryMedicine, MedicalHistory } from "./types";

// Display helpers for the medical history (SCOPE S15). Dates are kept as the
// family remembers them ("2015" or "2015-03"), so these never show a month or
// a day that nobody gave.

export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                       "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2015" -> "2015", "2015-03" -> "Mar 2015", "2015-03-10" -> "10 Mar 2015"
export function formatPartial(value: string): string {
  const [year, month, day] = value.split("-");
  if (!month) return year;
  const text = `${MONTHS[Number(month) - 1]} ${year}`;
  return day ? `${Number(day)} ${text}` : text;
}

// How long ago, in whole years. With only a year known it's "about".
export function howLong(since: string, today: Date): string {
  const [year, month] = since.split("-").map(Number);
  let years = today.getFullYear() - year;
  if (month && today.getMonth() + 1 < month) years -= 1; // this year's month hasn't come yet
  if (years < 1) return month ? "less than a year" : "since this year";
  return `${month ? "" : "about "}${years} year${years === 1 ? "" : "s"}`;
}

export function medicineName(m: { name: string; strength: string | null }): string {
  return `${m.name} ${m.strength ?? ""}`.trim();
}

// A local date as "2026-12-22".
export function isoDay(d: Date): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

// Taken today: not stopped, and its course (say, 5 days of an antibiotic) isn't over.
export function isCurrent(m: HistoryMedicine, today: string): boolean {
  return m.active && (m.end_date === null || m.end_date >= today);
}

export type TimelineItem = {
  key: string;
  date: string; // partial
  kind: HistoryKind | "medicine";
  title: string;
  note: string | null;
};

const ENTRY_TEXT: Record<HistoryEntry["kind"], { start: string; end: string }> = {
  condition: { start: "Diagnosed: ", end: "No longer has: " },
  allergy: { start: "Allergy found: ", end: "Allergy ended: " },
  surgery: { start: "", end: "Finished: " },
  past_medicine: { start: "Started ", end: "Stopped " },
};

// Everything with a known date, newest first. A medicine's start is only shown
// when the family gave it: the day its reminders began isn't the day it began.
export function timeline({ entries, medicines }: MedicalHistory, today: string): TimelineItem[] {
  const items: TimelineItem[] = [];
  for (const e of entries) {
    const text = ENTRY_TEXT[e.kind];
    if (e.since) {
      items.push({ key: `${e.id}-start`, date: e.since, kind: e.kind,
                   title: text.start + e.title, note: e.until ? null : e.details });
    }
    // An operation that started and ended together is one event.
    if (e.until && e.until !== e.since) {
      items.push({ key: `${e.id}-end`, date: e.until, kind: e.kind,
                   title: text.end + e.title, note: e.details });
    } else if (e.until) {
      items[items.length - 1].note = e.details;
    }
  }
  for (const m of medicines) {
    const reason = entries.find((e) => e.id === m.condition_id);
    if (m.taking_since) {
      items.push({ key: `${m.id}-start`, date: m.taking_since, kind: "medicine",
                   title: `Started ${medicineName(m)}`, note: reason ? `For ${reason.title}` : null });
    }
    if (m.end_date && !isCurrent(m, today)) {
      items.push({ key: `${m.id}-end`, date: m.end_date, kind: "medicine",
                   title: `Stopped ${medicineName(m)}`, note: null });
    }
  }
  return items.sort((a, b) => b.date.localeCompare(a.date));
}

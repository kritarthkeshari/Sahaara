import { BellRing, MessageCircleQuestionMark, Package, Siren, type LucideIcon } from "lucide-react";
import type { Alert, Parent } from "./types";

// What the places that show alerts share: the family pages, the chat and the SOS alarm.

// How often an open page asks for new messages and for SOS calls.
export const POLL_MS = 5000;

// Sent to the whole page when an alert is answered in one place, so the others reload at
// once instead of waiting for their next check.
export const ALERTS_CHANGED = "carebridge:alerts-changed";

export const KIND_TEXT: Record<Alert["kind"], string> = {
  missed_dose: "Missed dose",
  sos: "SOS",
  unknown_reply: "Reply needs a look",
  low_stock: "Running low",
};

export const KIND_ICON: Record<Alert["kind"], LucideIcon> = {
  missed_dose: BellRing,
  sos: Siren,
  unknown_reply: MessageCircleQuestionMark,
  low_stock: Package,
};

// The parent's own words, if there are any. Pressing the button five times is said once.
export function wordsOf({ details }: Alert): string[] {
  const said = [details.text, ...(details.again ?? []).map((call) => call.text)];
  return [...new Set(said)].filter((words): words is string => Boolean(words));
}

export function alertText(alert: Alert, parents: Parent[]): string {
  const who = parents.find((p) => p.id === alert.parent_id)?.name ?? "Parent";
  if (alert.kind === "low_stock") {
    const days = alert.details.days_left;
    const left = days === 0 ? "runs out today"
      : days == null ? "running out" : `about ${days} day${days === 1 ? "" : "s"} left`;
    return `${KIND_TEXT.low_stock}: ${who}'s ${alert.details.medicine ?? "medicine"} (${left})`;
  }
  const meds = alert.details.medicines?.join(", ");
  const when = alert.details.local_time ? ` at ${alert.details.local_time}` : "";
  return `${KIND_TEXT[alert.kind]}: ${who}${when}${meds ? ` (${meds})` : ""}`;
}

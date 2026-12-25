import { expect, test } from "vitest";
import { alertText, KIND_ICON, KIND_TEXT, wordsOf } from "./alerts";
import type { Alert, Parent } from "./types";

const parents: Parent[] = [{
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: "granted",
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
}];

const missed: Alert = {
  id: "a1", parent_id: "p1", kind: "missed_dose", status: "open",
  details: { medicines: ["Amlodipine 5 mg", "Metformin 500 mg"], local_time: "08:00" },
  created_at: "2026-12-17T04:00:00Z", acknowledged_at: null, resolution: null,
};

test("describes the alert in one line", () => {
  expect(alertText(missed, parents)).toBe(
    "Missed dose: Sunita at 08:00 (Amlodipine 5 mg, Metformin 500 mg)",
  );
  expect(alertText({ ...missed, kind: "sos", details: {} }, parents)).toBe("SOS: Sunita");
});

test("a low-stock alert says which medicine and how long it lasts", () => {
  const low = (days_left: number | null): Alert =>
    ({ ...missed, kind: "low_stock", details: { medicine: "Amlodipine 5 mg", days_left } });

  expect(alertText(low(2), parents)).toBe("Running low: Sunita's Amlodipine 5 mg (about 2 days left)");
  expect(alertText(low(1), parents)).toBe("Running low: Sunita's Amlodipine 5 mg (about 1 day left)");
  expect(alertText(low(0), parents)).toBe("Running low: Sunita's Amlodipine 5 mg (runs out today)");
  expect(alertText(low(null), parents)).toBe("Running low: Sunita's Amlodipine 5 mg (running out)");
});

test("a parent who isn't in the list is still an alert", () => {
  expect(alertText({ ...missed, parent_id: "p9" }, parents)).toMatch(/^Missed dose: Parent at 08:00/);
});

test("the parent's words: everything they said, each thing once", () => {
  const press = { source: "web_button" as const, at: "2026-12-17T04:01:00Z", text: "Pressed the help button" };
  const sos = (details: Alert["details"]): Alert => ({ ...missed, kind: "sos", details });

  expect(wordsOf(missed)).toEqual([]);
  expect(wordsOf(sos({ text: "gir gayi" }))).toEqual(["gir gayi"]);
  expect(wordsOf(sos({ text: press.text, again: [press, { ...press, text: "gir gayi" }, press] })))
    .toEqual([press.text, "gir gayi"]);
});

test("every kind of alert has words and an icon", () => {
  expect(Object.keys(KIND_ICON).sort()).toEqual(Object.keys(KIND_TEXT).sort());
});

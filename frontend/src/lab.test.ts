import { expect, test } from "vitest";
import { describeResult, formatDate, formatValue, rangeText } from "./lab";
import type { LabResult } from "./types";

test("values show as stored, without trailing zeros", () => {
  expect(formatValue(7.2)).toBe("7.2");
  expect(formatValue(126)).toBe("126");
  expect(formatValue(5.0)).toBe("5");
  expect(formatValue(0.1234)).toBe("0.123");
});

test("dates show day first and never shift a day", () => {
  expect(formatDate("2026-11-05")).toBe("05 Nov 2026");
  expect(formatDate("2026-01-01")).toBe("01 Jan 2026");
});

test("a range can have both ends, one end or none", () => {
  expect(rangeText(4, 5.6)).toBe("4–5.6");
  expect(rangeText(null, 100)).toBe("up to 100");
  expect(rangeText(40, null)).toBe("40 or more");
  expect(rangeText(null, null)).toBe("none printed");
});

const result = (over: Partial<LabResult> = {}): LabResult => ({
  id: "r1", report_id: "lr1", test: "hba1c", name: "HbA1c", value: 7.2, unit: "%",
  ref_low: 4, ref_high: 5.6, collected_on: "2026-11-05", position: "above", charted: true,
  ...over,
});

test("a result is described with its date, value and the lab's range", () => {
  expect(describeResult(result())).toBe("05 Nov 2026: 7.2 %, above the lab's range (4–5.6)");
  expect(describeResult(result({ ref_low: null, ref_high: null, position: "no_range" })))
    .toBe("05 Nov 2026: 7.2 %, no range printed");
});

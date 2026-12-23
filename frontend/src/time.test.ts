import { expect, test } from "vitest";
import { doseTime, whenText } from "./time";

test("times are shown in India time", () => {
  expect(doseTime("2026-12-17T02:30:00Z")).toBe("08:00");
  expect(doseTime("2026-12-17T15:30:00Z")).toBe("21:00");
});

test("something from today shows the time, something older the date too", () => {
  const now = new Date("2026-12-20T06:00:00Z"); // 11:30 in India
  expect(whenText("2026-12-20T04:00:00Z", now)).toBe("09:30");
  expect(whenText("2026-12-19T16:50:00Z", now)).toBe("19 Dec, 22:20");
});

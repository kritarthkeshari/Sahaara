import { expect, test } from "vitest";
import { formatPartial, howLong, isCurrent, isoDay, timeline } from "./history";
import { HISTORY } from "./test/history";

test("a date shows only the parts the family gave", () => {
  expect(formatPartial("2015")).toBe("2015");
  expect(formatPartial("2015-03")).toBe("Mar 2015");
  expect(formatPartial("2015-03-09")).toBe("9 Mar 2015");
});

test("how long is 'about' when only the year is known", () => {
  const today = new Date(2026, 11, 22); // 22 Dec 2026
  expect(howLong("2015", today)).toBe("about 11 years");
  expect(howLong("2015-06", today)).toBe("11 years");
  expect(howLong("2025-12", today)).toBe("1 year");
  expect(howLong("2026-02", today)).toBe("less than a year");
  expect(howLong("2026", today)).toBe("since this year");
  expect(howLong("2020-06", new Date(2026, 2, 1))).toBe("5 years"); // June hasn't come yet
});

test("the timeline is newest first and never invents a medicine's start", () => {
  const stopped = { ...HISTORY.medicines[1], id: "m3", name: "Aspirin", active: false, end_date: "2026-12-20" };
  const items = timeline({ ...HISTORY, medicines: [...HISTORY.medicines, stopped] }, "2026-12-22");

  expect(items.map((i) => `${i.date} ${i.title}`)).toEqual([
    "2026-12-20 Stopped Aspirin",
    "2021-03 Cataract operation", // started and ended together: one event
    "2019 Stopped Ramipril",
    "2018 Started Ramipril",
    "2015-06 Started Metformin 500 mg",
    "2015 Diagnosed: Type 2 diabetes",
  ]);
  expect(items.find((i) => i.title.includes("Metformin"))?.note).toBe("For Type 2 diabetes");
  expect(items.find((i) => i.title.includes("Cataract"))?.note).toBe("Left eye");
});

test("a finished course is no longer current, and shows in the timeline", () => {
  const course = { ...HISTORY.medicines[1], end_date: "2026-12-10" };
  expect(isCurrent(course, "2026-12-10")).toBe(true); // the last day still counts
  expect(isCurrent(course, "2026-12-11")).toBe(false);
  expect(isCurrent({ ...course, end_date: null, active: false }, "2026-12-01")).toBe(false);
  expect(isoDay(new Date(2026, 0, 5))).toBe("2026-01-05");

  const titles = timeline({ ...HISTORY, medicines: [course] }, "2026-12-22").map((i) => i.title);
  expect(titles).toContain("Stopped Omeprazole");
});

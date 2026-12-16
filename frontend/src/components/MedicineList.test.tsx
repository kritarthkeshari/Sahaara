import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { Medicine } from "../types";
import MedicineList, { scheduleText } from "./MedicineList";

afterEach(cleanup);

const medicine = (over: Partial<Medicine> = {}): Medicine => ({
  id: "m1", name: "Amlodipine", strength: "5 mg", units_per_dose: 1, frequency: "daily",
  instructions: null, end_date: null,
  schedules: [
    { slot: "morning", time_of_day: "08:00:00", days_of_week: [] },
    { slot: "night", time_of_day: "21:00:00", days_of_week: [] },
  ],
  ...over,
});

test("daily medicines list their times every day", () => {
  expect(scheduleText(medicine())).toBe("08:00, 21:00 · every day");
});

test("weekly medicines name the day", () => {
  const weekly = medicine({
    frequency: "weekly",
    schedules: [{ slot: "morning", time_of_day: "08:00:00", days_of_week: ["sunday"] }],
  });
  expect(scheduleText(weekly)).toBe("08:00 · every sunday");
});

test("as-needed medicines say there are no reminders", () => {
  expect(scheduleText(medicine({ frequency: "as_needed", schedules: [] }))).toBe(
    "Only when needed (no reminders)",
  );
});

test("empty list says so", () => {
  render(<MedicineList medicines={[]} />);
  expect(screen.getByText("No medicines yet.")).toBeTruthy();
});

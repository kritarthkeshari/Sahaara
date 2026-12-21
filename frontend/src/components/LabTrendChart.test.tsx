import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import type { LabResult, LabTest } from "../types";
import LabTrendChart, { niceAxis, plotPoints, yPercent } from "./LabTrendChart";

afterEach(cleanup);

const HBA1C: LabTest = { key: "hba1c", name: "HbA1c", unit: "%" };

const result = (id: string, day: string, value: number, over: Partial<LabResult> = {}): LabResult => ({
  id, report_id: `lr-${id}`, test: "hba1c", name: "HbA1c", value, unit: "%", ref_low: 4,
  ref_high: 5.6, collected_on: day, position: value > 5.6 ? "above" : "within", charted: true,
  ...over,
});

test("the axis uses clean steps and covers the values and the range", () => {
  expect(niceAxis([7.2, 6.8, 4, 5.6])).toEqual({ low: 4, high: 8, ticks: [4, 6, 8] });
  expect(niceAxis([126, 110, 70, 100]).ticks).toEqual([60, 80, 100, 120, 140]);
  expect(niceAxis([0.9, 1.1, 0.7, 1.3]).ticks).toEqual([0.6, 0.8, 1, 1.2, 1.4]);
  expect(niceAxis([5]).ticks).toEqual([4.5, 5, 5.5]); // one number still gets room
});

test("points follow the calendar, not the order", () => {
  const axis = { low: 4, high: 8, ticks: [4, 6, 8] };
  const points = plotPoints([result("a", "2026-01-01", 8), result("b", "2026-01-11", 6),
                             result("c", "2026-02-10", 4)], axis);
  expect(points.map((p) => Math.round(p.x))).toEqual([4, 27, 96]); // 10 of 40 days in
  expect(points.map((p) => p.y)).toEqual([0, 50, 100]);
  expect(yPercent(7, axis)).toBe(25);
});

test("two or more values draw a point each, with the date and range as its label", () => {
  render(<LabTrendChart test={HBA1C} results={[
    result("a", "2026-05-05", 7.8), result("b", "2026-08-05", 7.2), result("c", "2026-11-05", 6.9),
  ]} />);

  expect(screen.getByText("6.9")).toBeTruthy(); // the latest value, large
  expect(screen.getByText("high 5.6")).toBeTruthy();
  expect(screen.getByText("low 4")).toBeTruthy();
  const point = screen.getByLabelText("05 Aug 2026: 7.2 %, above the lab's range (4–5.6)");
  expect(screen.queryByRole("tooltip")).toBeNull();

  fireEvent.focus(point); // the keyboard gets the same tooltip as the mouse
  expect(screen.getByRole("tooltip").textContent).toContain("7.2 %05 Aug 2026");
  fireEvent.blur(point);
  expect(screen.queryByRole("tooltip")).toBeNull();
});

test("one value is shown, but no line yet", () => {
  render(<LabTrendChart test={HBA1C} results={[result("a", "2026-11-05", 7.2)]} />);

  expect(screen.getByText(/One value so far/)).toBeTruthy();
  expect(screen.queryByLabelText(/05 Nov 2026/)).toBeNull();
});

test("a value in another unit is never drawn or converted", () => {
  const sugar: LabTest = { key: "glucose_fasting", name: "Fasting blood sugar", unit: "mg/dL" };
  const s = (id: string, day: string, value: number, unit = "mg/dL") =>
    result(id, day, value, { test: "glucose_fasting", unit, ref_low: 70, ref_high: 100,
                             charted: unit === "mg/dL" });
  render(<LabTrendChart test={sugar} results={[
    s("a", "2026-05-05", 130), s("b", "2026-08-05", 7.1, "mmol/L"), s("c", "2026-11-05", 118),
  ]} />);

  expect(screen.getAllByLabelText(/mg\/dL/)).toHaveLength(2);
  expect(screen.queryByLabelText(/mmol\/L/)).toBeNull();
  expect(screen.getByText(/1 value is in another unit/)).toBeTruthy();
});

test("only values in another unit: not charted", () => {
  render(<LabTrendChart test={HBA1C} results={[result("a", "2026-11-05", 53, { unit: "mmol/mol", charted: false })]} />);
  expect(screen.getByText(/Not charted: the values are not in %/)).toBeTruthy();
});

test("range ends too close to read get one label", () => {
  const sugar: LabTest = { key: "glucose_fasting", name: "Fasting blood sugar", unit: "mg/dL" };
  const s = (id: string, day: string, value: number) =>
    result(id, day, value, { test: "glucose_fasting", unit: "mg/dL", ref_low: 70, ref_high: 100 });
  render(<LabTrendChart test={sugar} results={[s("a", "2026-05-05", 300), s("b", "2026-11-05", 280)]} />);

  expect(screen.getByText("70–100")).toBeTruthy(); // 0 to 300 on the axis: 12px apart
  expect(screen.queryByText("high 100")).toBeNull();
});

import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { LAB_TESTS } from "../test/labTests";
import type { LabResult } from "../types";
import LabResults from "./LabResults";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const result = (id: string, test: string, name: string, day: string, value: number,
                unit: string, over: Partial<LabResult> = {}): LabResult => ({
  id, report_id: "lr1", test, name, value, unit, ref_low: null, ref_high: null,
  collected_on: day, position: "no_range", charted: true, ...over,
});

test("no approved values yet", async () => {
  fakeFetch({ "GET /parents/p1/lab-results": { body: [] }, "GET /lab-tests": { body: LAB_TESTS } });
  render(<LabResults parentId="p1" />);
  expect(await screen.findByText(/No lab values yet/)).toBeTruthy();
});

test("one chart per test in the app's order, and every value in the table, newest first",
  async () => {
    // The API sends oldest first, sugar after HbA1c within a day.
    fakeFetch({
      "GET /lab-tests": { body: LAB_TESTS },
      "GET /parents/p1/lab-results": { body: [
        result("a", "glucose_fasting", "Fasting blood sugar", "2026-05-05", 7.1, "mmol/L",
               { charted: false }),
        result("b", "hba1c", "HbA1c", "2026-11-05", 7.2, "%",
               { ref_low: 4, ref_high: 5.6, position: "above" }),
        result("c", "glucose_fasting", "Fasting blood sugar", "2026-11-05", 126, "mg/dL"),
      ] },
    });
    render(<LabResults parentId="p1" />);

    const headings = await screen.findAllByRole("heading", { level: 3 });
    expect(headings.map((h) => h.textContent)).toEqual(["HbA1c", "Fasting blood sugar"]);

    const rows = screen.getAllByRole("row").slice(1); // after the header
    expect(rows.map((r) => within(r).getAllByRole("cell")[1].textContent))
      .toEqual(["HbA1c", "Fasting blood sugar", "Fasting blood sugar"]);
    expect(rows[0].textContent).toContain("above the lab's range");
    expect(rows[2].textContent).toContain("another unit: not charted");
  });

test("a loading error is shown", async () => {
  fakeFetch({ "GET /parents/p1/lab-results": { status: 404, body: { detail: "Parent not found" } },
              "GET /lab-tests": { body: LAB_TESTS } });
  render(<LabResults parentId="p1" />);
  expect(await screen.findByText("Parent not found")).toBeTruthy();
});

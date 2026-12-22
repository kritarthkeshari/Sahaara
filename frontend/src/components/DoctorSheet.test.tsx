import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { EMPTY_HISTORY, HISTORY } from "../test/history";
import type { LabResult, Parent } from "../types";
import DoctorSheet, { labRows } from "./DoctorSheet";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const parent = { id: "p1", name: "Sunita" } as Parent;

const lab = (test: string, collected_on: string, value: number, position: LabResult["position"] = "within"): LabResult => ({
  id: `${test}-${collected_on}`, report_id: "r", test, name: test.toUpperCase(), value, unit: "%",
  ref_low: 4, ref_high: 5.6, collected_on, position, charted: true,
});

const day = (d: string, taken: number, missed = 0, not_sent = 0, pending = 0) =>
  ({ day: d, taken, missed, not_sent, pending });

const finished = { ...HISTORY.medicines[1], id: "m9", name: "Amoxicillin", end_date: "2020-01-05" };

const FULL = {
  "GET /parents/p1/history": { body: { ...HISTORY, medicines: [...HISTORY.medicines, finished] } },
  "GET /parents/p1/medicines": { body: [{
    id: "m1", name: "Metformin", strength: "500 mg", units_per_dose: 1, frequency: "daily",
    instructions: null, end_date: null,
    schedules: [{ slot: "night", time_of_day: "21:00:00", days_of_week: [] }] }] },
  "GET /parents/p1/adherence?days=14": { body: [day("2026-12-16", 2, 1), day("2026-12-17", 3, 0, 1, 2)] },
  "GET /parents/p1/lab-results": { body: [lab("hba1c", "2026-08-01", 7.8, "above"), lab("hba1c", "2026-11-05", 7.2, "above")] },
};

const row = (text: string) => screen.getByText(text).closest("tr")!.textContent;

test("puts the family's records on one sheet", async () => {
  fakeFetch(FULL);
  render(<DoctorSheet parent={parent} onBack={() => {}} />);

  expect((await screen.findByText(/Penicillin \(Rash\)/)).textContent).toContain("Allergies");
  expect(row("Metformin 500 mg")).toContain("1 per dose · 21:00 · every day");
  expect(row("Metformin 500 mg")).toContain("Jun 2015Type 2 diabetes");
  expect(row("Omeprazole")).toContain("Not recordedNot recorded");
  // Doses still to come (2) aren't counted as due.
  expect(screen.getByText("5 of 7 taken").parentElement!.textContent)
    .toMatch(/1 missed, 1 not asked.*Missed on: Wed,? 16 Dec \(1\)/);
  expect(row("HBA1C")).toMatch(/7\.2 % \(05 Nov 2026\), above the lab's range.*7\.8 % \(01 Aug 2026\)/);
});

test("a finished course is a past medicine, not a current one", async () => {
  fakeFetch(FULL);
  render(<DoctorSheet parent={parent} onBack={() => {}} />);
  const item = await screen.findByText(/Amoxicillin, ended 5 Jan 2020/);
  expect(item.closest("table")).toBeNull();
});

test("empty records say 'not recorded', never 'none' as a fact", async () => {
  fakeFetch({ "GET /parents/p1/history": { body: EMPTY_HISTORY }, "GET /parents/p1/medicines": { body: [] },
              "GET /parents/p1/adherence?days=14": { body: [] }, "GET /parents/p1/lab-results": { body: [] } });
  render(<DoctorSheet parent={parent} onBack={() => {}} />);
  expect(await screen.findByText(/none recorded. Please ask/)).toBeTruthy();
  expect(screen.getByText("No doses recorded in this period.")).toBeTruthy();
  expect(screen.getByText(/Age not recorded · Blood group: not recorded/)).toBeTruthy();
});

test("prints only when everything has loaded; a failed part shows no sheet", async () => {
  const print = vi.fn();
  vi.stubGlobal("print", print);
  fakeFetch(FULL);
  render(<DoctorSheet parent={parent} onBack={() => {}} />);
  const button = screen.getByText("Print or save as PDF") as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  await screen.findByText("Taking now");
  fireEvent.click(button);
  expect(print).toHaveBeenCalledOnce();
  cleanup();

  fakeFetch({ ...FULL, "GET /parents/p1/lab-results": { status: 500, body: { detail: "Server error" } } });
  render(<DoctorSheet parent={parent} onBack={() => {}} />);
  expect((await screen.findByRole("alert")).textContent).toBe("Server error");
  expect(screen.queryByText("Taking now")).toBeNull();
});

test("lab rows keep the newest value and at most three before it", () => {
  const dates = ["2026-01-01", "2026-05-01", "2026-03-01", "2026-02-01", "2026-04-01"];
  const [only] = labRows(dates.map((d) => lab("tsh", d, 2)));
  expect(only.latest.collected_on).toBe("2026-05-01");
  expect(only.earlier.map((r) => r.collected_on)).toEqual(["2026-04-01", "2026-03-01", "2026-02-01"]);
});

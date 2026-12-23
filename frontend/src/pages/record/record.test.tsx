import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { address, asked, CAREGIVER, closeApp, EARNER, openApp, pageTitle } from "../../test/app";
import { HISTORY } from "../../test/history";
import { REMEDIES } from "../../test/remedies";
import type { DoseEvent, Medicine } from "../../types";

// The pages with one parent's records, one per tab, and the two review pages.

beforeEach(() => {
  vi.stubGlobal("URL", class extends URL { static createObjectURL = () => "blob:photo"; });
});

afterEach(closeApp);

const RECORD = "/family/f1/parents/p1";

test.each([[EARNER, "Mark taken"], [CAREGIVER, "I gave it"]])(
  "Today: a due dose can be marked by $role", async (role, button) => {
    const dose: DoseEvent = {
      id: "d1", medicine_name: "Amlodipine", strength: "5 mg", slot: "morning", status: "reminded",
      scheduled_at: "2026-12-17T02:30:00Z", reminded_at: null, followed_up_at: null, resolved_at: null,
      confirmed_via: null,
    };
    openApp(RECORD, { roles: [role], routes: {
      "GET /parents/p1/dose-events": { body: [dose] },
      "POST /dose-events/d1/confirm": { body: { ...dose, status: "taken" } } } });

    fireEvent.click(await screen.findByText(button));

    expect(await screen.findByText("Taken")).toBeTruthy();
    expect(screen.getByText("Last 14 days")).toBeTruthy();
  });

// --- Medicines, and checking a prescription ---

const AMLODIPINE: Medicine = {
  id: "m1", name: "Amlodipine", strength: "5 mg", units_per_dose: 1, frequency: "daily",
  instructions: null, end_date: null,
  schedules: [{ slot: "morning", time_of_day: "08:00:00", days_of_week: [] }],
};

const prescription = (status: string) => ({
  id: "rx1", parent_id: "p1", status, created_at: "2026-12-16T10:00:00Z",
  extracted: { multiple_patients: false, unreadable_parts: [], medicines: [{
    name: "Amlodipine", strength: "5 mg", form: "tablet", units_per_dose: 1, frequency: "daily",
    timings: ["morning"], days_of_week: [], duration_days: null, instructions: null, confidence: 0.9,
    needs_review: false }] },
});

test("approving a prescription goes back to the medicines, with the new one on the list", async () => {
  let approved = false;
  openApp(`${RECORD}/medicines`, { routes: {
    "GET /parents/p1/medicines": () => ({ body: approved ? [AMLODIPINE] : [] }),
    "GET /parents/p1/prescriptions": () => ({ body: [prescription(approved ? "approved" : "needs_review")] }),
    "GET /prescriptions/rx1": { body: prescription("needs_review") },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: { allergies: [], warnings: [], current: [] } },
    "POST /prescriptions/rx1/approve": () => {
      approved = true;
      return { body: [] };
    },
  } });
  expect(await screen.findByText("No medicines yet.")).toBeTruthy();

  fireEvent.click(await screen.findByText("Review"));
  const approve = await screen.findByText("Approve and start reminders") as HTMLButtonElement;
  expect(address()).toBe(`${RECORD}/medicines/prescriptions/rx1`);
  await waitFor(() => expect(approve.disabled).toBe(false)); // the safety check is in
  fireEvent.click(approve);

  expect(await screen.findByText("08:00 · every day")).toBeTruthy();
  expect(await screen.findByText("Approved")).toBeTruthy();
  expect(address()).toBe(`${RECORD}/medicines`);
});

test("medicines that can't be loaded aren't shown as an empty list", async () => {
  openApp(`${RECORD}/medicines`, { routes: {
    "GET /parents/p1/medicines": { status: 500, body: { detail: "Server error" } } } });

  expect((await screen.findByRole("alert")).textContent).toBe("Server error");
  expect(screen.queryByText("No medicines yet.")).toBeNull();
});

test.each([
  ["medicines/prescriptions/rx1", "medicines", "/prescriptions/rx1"],
  ["labs/reports/lr1", "labs", "/lab-reports/lr1"],
])("a caregiver who opens the address %s is sent back: only the earner approves", async (page, list, api) => {
  const calls = openApp(`${RECORD}/${page}`, { roles: [CAREGIVER] });

  await waitFor(() => expect(address()).toBe(`${RECORD}/${list}`));
  expect(asked(calls, api)).toBe(0);
});

// --- Lab results, and checking a lab report ---

const report = (status: string) => ({
  id: "lr1", parent_id: "p1", kind: "lab_report", file_name: "lab.jpg", mime_type: "image/jpeg",
  status, created_at: "2026-12-20T10:00:00Z", prompt_version: "lab_v1", approved_at: null,
  extracted: { is_lab_report: true, collected_on: "2026-11-05", other_tests: [], unreadable_parts: [],
    results: [{ test: "hba1c", name_on_report: "HbA1c", value: 7.2, unit: "%", ref_low: 4, ref_high: 5.6,
                confidence: 0.95, needs_review: false }] },
});

test("approving a lab report goes back to the results, with the new value on them", async () => {
  let approved = false;
  openApp(`${RECORD}/labs`, { routes: {
    "GET /parents/p1/lab-reports": () => ({ body: [report(approved ? "approved" : "needs_review")] }),
    "GET /parents/p1/lab-results": () => ({ body: approved ? [{
      id: "r1", report_id: "lr1", test: "hba1c", name: "HbA1c", value: 7.2, unit: "%", ref_low: 4,
      ref_high: 5.6, collected_on: "2026-11-05", position: "above", charted: true }] : [] }),
    "GET /lab-reports/lr1": { body: report("needs_review") },
    "GET /lab-reports/lr1/file": { body: null },
    "POST /lab-reports/lr1/approve": () => {
      approved = true;
      return { body: [] };
    },
  } });
  expect(await screen.findByText(/No lab values yet/)).toBeTruthy();

  fireEvent.click(await screen.findByText("Review"));
  const approve = await screen.findByText("Approve and save values");
  expect(address()).toBe(`${RECORD}/labs/reports/lr1`);
  fireEvent.click(approve);

  expect(await screen.findByRole("heading", { level: 3, name: /HbA1c/ })).toBeTruthy();
  expect(address()).toBe(`${RECORD}/labs`);
});

// --- The other tabs ---

test("History: the earner can write in it, a caregiver only reads it", async () => {
  openApp(`${RECORD}/history`, { routes: { "GET /parents/p1/history": { body: HISTORY } } });
  await screen.findByText("Penicillin");
  expect(screen.getByText("Add to history")).toBeTruthy();
  closeApp();

  openApp(`${RECORD}/history`, { roles: [CAREGIVER], routes: { "GET /parents/p1/history": { body: HISTORY } } });
  await screen.findByText("Penicillin");
  expect(screen.queryByText("Add to history")).toBeNull();
});

test("Stock: a caregiver can record refills too", async () => {
  openApp(`${RECORD}/stock`, { roles: [CAREGIVER], routes: { "GET /parents/p1/stock": { body: [{
    medicine_id: "m1", name: "Amlodipine", strength: "5 mg", tracked: true, units_left: 10, units_used: 5,
    units_per_dose: 1, units_per_dose_assumed: false, daily_use: 1, days_left: 10,
    runs_out_on: "2026-12-30", last_refill_at: null }] } } });

  expect(await screen.findByText("Add refill")).toBeTruthy();
});

test("Remedies are checked again each time the page opens", async () => {
  const calls = openApp(`${RECORD}/remedies`, { routes: { "GET /parents/p1/remedies": { body: REMEDIES } } });
  expect(await screen.findByText("Less salt")).toBeTruthy();

  fireEvent.click(screen.getByRole("link", { name: "History" }));
  await screen.findByText("Medical history");
  fireEvent.click(screen.getByRole("link", { name: "Remedies" }));

  expect(await screen.findByText("Less salt")).toBeTruthy();
  expect(asked(calls, "/parents/p1/remedies")).toBe(2); // a change in the history counts at once
});

test("Messages says what is stored and what isn't", async () => {
  openApp(`${RECORD}/messages`);

  expect(await screen.findByText(/Their own words aren't stored/)).toBeTruthy();
  expect(await screen.findByText("No messages yet.")).toBeTruthy();
});

test("the doctor visit sheet opens from any tab, for a caregiver too", async () => {
  openApp(`${RECORD}/stock`, { roles: [CAREGIVER] });
  await pageTitle("Sunita");

  fireEvent.click(screen.getByRole("link", { name: "Doctor visit sheet" }));

  expect(await screen.findByText("Questions for the doctor")).toBeTruthy();
  expect(address()).toBe(`${RECORD}/doctor-sheet`);
});

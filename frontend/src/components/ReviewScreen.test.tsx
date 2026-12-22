import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { ExtractedMedicine, PrescriptionCheck } from "../types";
import ReviewScreen, { toPayload, toRow } from "./ReviewScreen";

const med = (over: Partial<ExtractedMedicine> = {}): ExtractedMedicine => ({
  name: "Amlodipine", strength: "5 mg", form: "tablet", units_per_dose: 1,
  frequency: "daily", timings: ["morning"], days_of_week: [], duration_days: 30,
  instructions: null, confidence: 0.9, needs_review: false, ...over,
});

const prescription = (meds: ExtractedMedicine[], status = "needs_review") => ({
  id: "rx1", parent_id: "p1", status, created_at: "2026-12-16T10:00:00Z",
  extracted: status === "failed" ? null
    : { medicines: meds, multiple_patients: false, unreadable_parts: [] },
});

// The safety check's answer when the parent takes nothing yet and has no allergies.
const NOTHING_TO_CHECK: PrescriptionCheck = { allergies: [], warnings: [], current: [] };

// Approving waits for the safety check of the latest edit.
async function clickApprove() {
  const button = await screen.findByText("Approve and start reminders") as HTMLButtonElement;
  await waitFor(() => expect(button.disabled).toBe(false));
  fireEvent.click(button);
}

beforeEach(() => {
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:photo" });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows the AI's medicines and highlights the unsure ones", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med(), med({ name: "Paracetamol", needs_review: true })]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: NOTHING_TO_CHECK },
  });

  render(<ReviewScreen prescriptionId="rx1" onDone={() => {}} />);

  const second = await screen.findByLabelText("Name 2");
  expect((second as HTMLInputElement).value).toBe("Paracetamol");
  expect(second.closest("tr")?.dataset.flagged).toBe("true");
  expect(screen.getByLabelText("Name 1").closest("tr")?.dataset.flagged).toBe("false");
  expect(await screen.findByAltText("Prescription photo")).toBeTruthy();
});

test("approving sends the edited list, then returns", async () => {
  const onDone = vi.fn();
  const calls = fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med({ timings: [] })]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: NOTHING_TO_CHECK },
    "POST /prescriptions/rx1/approve": { body: [] },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={onDone} />);

  fireEvent.change(await screen.findByLabelText("Name 1"), { target: { value: "Amlodipine besylate" } });
  fireEvent.click(screen.getByLabelText("night 1")); // the AI left the time blank
  await clickApprove();

  await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
  const sent = JSON.parse(calls.find((c) => c.path.endsWith("/approve"))!.init.body as string);
  expect(sent.medicines[0]).toMatchObject({ name: "Amlodipine besylate", timings: ["night"] });
});

test("shows the server's reason when approval is refused", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med({ timings: [] })]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: NOTHING_TO_CHECK },
    "POST /prescriptions/rx1/approve": {
      status: 422, body: { detail: [{ msg: "Value error, Amlodipine: choose at least one time of day" }] },
    },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={() => {}} />);

  await clickApprove();

  expect(await screen.findByText("Amlodipine: choose at least one time of day")).toBeTruthy();
});

test("a failed reading starts with one empty row to type into", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([], "failed") },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: NOTHING_TO_CHECK },
  });

  render(<ReviewScreen prescriptionId="rx1" onDone={() => {}} />);

  expect(await screen.findByText(/couldn't read this photo/)).toBeTruthy();
  expect((screen.getByLabelText("Name 1") as HTMLInputElement).value).toBe("");
});

test("reject calls the reject endpoint", async () => {
  const onDone = vi.fn();
  const calls = fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med()]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { body: NOTHING_TO_CHECK },
    "POST /prescriptions/rx1/reject": { body: {} },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={onDone} />);

  fireEvent.click(await screen.findByText("Reject"));

  await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
  expect(calls.some((c) => c.method === "POST" && c.path === "/prescriptions/rx1/reject")).toBe(true);
});

test("payload drops times for SOS and keeps the day only for weekly", () => {
  const sos = toPayload({ ...toRow(med()), frequency: "as_needed", timings: ["morning"] });
  const daily = toPayload({ ...toRow(med()), day: "sunday" });
  const weekly = toPayload({ ...toRow(med()), frequency: "weekly", day: "sunday" });

  expect(sos.timings).toEqual([]);
  expect(daily.days_of_week).toEqual([]);
  expect(weekly.days_of_week).toEqual(["sunday"]);
});

test("blank number fields become null, not 0", () => {
  const p = toPayload({ ...toRow(med()), units: "", duration: "" });

  expect(p.units_per_dose).toBeNull();
  expect(p.duration_days).toBeNull();
});

// --- The safety check (S17) ---

const CURRENT: PrescriptionCheck = {
  allergies: ["Penicillin"], warnings: [],
  current: [
    { id: "m1", name: "Amlodipine", strength: "2.5 mg", status: "changed", matched: "Amlodipine",
      changes: ["strength: 2.5 mg → 5 mg"] },
    { id: "m2", name: "Losartan", strength: "50 mg", status: "missing", matched: null, changes: [] },
  ],
};

function open(check: PrescriptionCheck | (() => { body: PrescriptionCheck })) {
  const calls = fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med()]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": typeof check === "function" ? check : { body: check },
    "POST /prescriptions/rx1/approve": { body: [] },
  });
  const onDone = vi.fn();
  render(<ReviewScreen prescriptionId="rx1" onDone={onDone} />);
  const approved = async () => {
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    return JSON.parse(calls.find((c) => c.path.endsWith("/approve"))!.init.body as string);
  };
  return { calls, approved };
}

test("a replaced medicine is stopped by default; a missing one only if the earner says so", async () => {
  const { approved } = open(CURRENT);
  expect(await screen.findByText(/strength: 2.5 mg → 5 mg/)).toBeTruthy();
  const replaced = screen.getByLabelText(/Stop the old Amlodipine/) as HTMLInputElement;
  const missing = screen.getByLabelText(/Stop the old Losartan/) as HTMLInputElement;
  expect([replaced.checked, missing.checked]).toEqual([true, false]);

  fireEvent.click(replaced); // keep both: warned about double doses
  expect(screen.getByText(/could be taken twice/)).toBeTruthy();
  fireEvent.click(missing);
  await clickApprove();
  expect((await approved()).stop_medicine_ids).toEqual(["m2"]);
});

test("an allergy match blocks approval until it's confirmed, and again after a new match", async () => {
  const warn = (medicine: string): PrescriptionCheck => ({
    allergies: ["Penicillin"], current: [],
    warnings: [{ medicine, allergy: "Penicillin", reason: `${medicine} and Penicillin are both penicillin antibiotics` }],
  });
  let answer = warn("Amoxicillin");
  const { approved } = open(() => ({ body: answer }));
  await screen.findByText(/Amoxicillin and Penicillin/);
  const button = () => screen.getByText("Approve and start reminders") as HTMLButtonElement;
  expect(button().disabled).toBe(true);
  fireEvent.click(screen.getByLabelText("I checked this with the doctor"));
  expect(button().disabled).toBe(false);

  answer = warn("Ampicillin");
  fireEvent.change(screen.getByLabelText("Name 1"), { target: { value: "Ampicillin" } });
  expect(button().disabled).toBe(true); // at once, before the new check is back
  await screen.findByText(/Ampicillin and Penicillin/);
  expect(button().disabled).toBe(true);
  fireEvent.click(screen.getByLabelText("I checked this with the doctor"));
  await clickApprove();
  expect((await approved()).allergy_confirmed).toBe(true);
});

test("no match is never shown as safe", async () => {
  open(NOTHING_TO_CHECK);
  expect(await screen.findByText(/No allergies are recorded, so none could be checked/)).toBeTruthy();
  expect(screen.getByText(/No match doesn't mean a medicine is safe/)).toBeTruthy();
});

test("if the check fails, approving isn't possible", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med()]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/check": { status: 500, body: { detail: "Server error" } },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={() => {}} />);
  expect((await screen.findByText("Server error")).getAttribute("role")).toBe("alert");
  expect((screen.getByText("Approve and start reminders") as HTMLButtonElement).disabled).toBe(true);
});

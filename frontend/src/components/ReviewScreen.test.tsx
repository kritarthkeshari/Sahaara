import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { ExtractedMedicine } from "../types";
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
    "POST /prescriptions/rx1/approve": { body: [] },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={onDone} />);

  fireEvent.change(await screen.findByLabelText("Name 1"), { target: { value: "Amlodipine besylate" } });
  fireEvent.click(screen.getByLabelText("night 1")); // the AI left the time blank
  fireEvent.click(screen.getByText("Approve and start reminders"));

  await vi.waitFor(() => expect(onDone).toHaveBeenCalled());
  const sent = JSON.parse(calls.find((c) => c.method === "POST")!.init.body as string);
  expect(sent.medicines[0]).toMatchObject({ name: "Amlodipine besylate", timings: ["night"] });
});

test("shows the server's reason when approval is refused", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([med({ timings: [] })]) },
    "GET /prescriptions/rx1/file": { body: null },
    "POST /prescriptions/rx1/approve": {
      status: 422, body: { detail: [{ msg: "Value error, Amlodipine: choose at least one time of day" }] },
    },
  });
  render(<ReviewScreen prescriptionId="rx1" onDone={() => {}} />);

  fireEvent.click(await screen.findByText("Approve and start reminders"));

  expect(await screen.findByText("Amlodipine: choose at least one time of day")).toBeTruthy();
});

test("a failed reading starts with one empty row to type into", async () => {
  fakeFetch({
    "GET /prescriptions/rx1": { body: prescription([], "failed") },
    "GET /prescriptions/rx1/file": { body: null },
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

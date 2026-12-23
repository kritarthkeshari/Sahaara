import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { LAB_TESTS } from "../test/labTests";
import type { ExtractedLabResult, LabReport } from "../types";
import LabReviewScreen, { toLabPayload, toLabRow } from "./LabReviewScreen";

beforeEach(() => {
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:photo" });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const value = (over: Partial<ExtractedLabResult> = {}): ExtractedLabResult => ({
  test: "hba1c", name_on_report: "Glycated Haemoglobin", value: 7.2, unit: "%", ref_low: 4,
  ref_high: 5.6, confidence: 0.95, needs_review: false, ...over,
});

const report = (over: Partial<NonNullable<LabReport["extracted"]>> = {}, status = "needs_review"): LabReport => ({
  id: "lr1", parent_id: "p1", kind: "lab_report", file_name: "lab.jpg", mime_type: "image/jpeg",
  status: status as LabReport["status"], created_at: "2026-12-20T10:00:00Z", prompt_version: "lab_v1",
  approved_at: null,
  extracted: status === "failed" ? null : {
    is_lab_report: true, collected_on: "2026-11-05", other_tests: [], unreadable_parts: [],
    results: [value(), value({ test: "glucose_fasting", name_on_report: "FBS", value: 1260,
                               unit: "mg/dL", ref_low: 70, ref_high: 100, needs_review: true })],
    ...over,
  },
});

const routes = (r: LabReport, more = {}) => ({
  "GET /lab-reports/lr1": { body: r },
  "GET /lab-tests": { body: LAB_TESTS },
  "GET /lab-reports/lr1/file": { body: null },
  ...more,
});

const approveBody = (calls: { method: string; path: string; init: RequestInit }[]) =>
  JSON.parse(calls.find((c) => c.path.endsWith("/approve"))!.init.body as string);

test("rows, flags and numbers come from the AI's reading", () => {
  expect(toLabRow(value({ value: null }))).toMatchObject({ value: "", flagged: true });
  expect(toLabPayload({ test: "hba1c", nameOnReport: "", value: " 7.20 ", unit: "%", low: "",
                        high: "5.6", flagged: false }))
    .toEqual({ test: "hba1c", value: "7.20", unit: "%", ref_low: null, ref_high: "5.6" });
});

test("shows the values next to the photo and highlights the flagged ones", async () => {
  fakeFetch(routes(report()));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  const second = await screen.findByLabelText("Value 2");
  expect((second as HTMLInputElement).value).toBe("1260");
  expect(second.closest("li")?.dataset.flagged).toBe("true");
  expect(screen.getByLabelText("Value 1").closest("li")?.dataset.flagged).toBe("false");
  expect((screen.getByLabelText(/Date the sample was taken/) as HTMLInputElement).value).toBe("2026-11-05");
  expect(await screen.findByAltText("Lab report photo")).toBeTruthy();
});

test("approving sends the date and the values as fixed, then returns", async () => {
  const onDone = vi.fn();
  const calls = fakeFetch(routes(report(), { "POST /lab-reports/lr1/approve": { body: [] } }));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={onDone} />);

  fireEvent.change(await screen.findByLabelText("Value 2"), { target: { value: "126" } }); // slipped decimal
  fireEvent.click(screen.getByText("Approve and save values"));

  await waitFor(() => expect(onDone).toHaveBeenCalled());
  const sent = approveBody(calls);
  expect(sent.collected_on).toBe("2026-11-05");
  expect(sent.results).toEqual([
    { test: "hba1c", value: "7.2", unit: "%", ref_low: "4", ref_high: "5.6" },
    { test: "glucose_fasting", value: "126", unit: "mg/dL", ref_low: "70", ref_high: "100" },
  ]);
});

test("removing a row and adding a test change what is sent", async () => {
  const calls = fakeFetch(routes(report(), { "POST /lab-reports/lr1/approve": { body: [] } }));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  await screen.findByLabelText("Value 2");
  fireEvent.click(screen.getAllByText("Remove")[1]);
  fireEvent.click(screen.getByText("Add a test"));
  fireEvent.change(screen.getByLabelText("Test 2"), { target: { value: "tsh" } });
  expect((screen.getByLabelText("Unit 2") as HTMLInputElement).value).toBe("µIU/mL"); // its chart unit
  expect((screen.getByText("Approve and save values") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Value 2"), { target: { value: "3.1" } });
  fireEvent.click(screen.getByText("Approve and save values"));

  await waitFor(() => expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(true));
  expect(approveBody(calls).results.map((r: { test: string }) => r.test)).toEqual(["hba1c", "tsh"]);
});

test("without a printed sample date, approval waits until one is typed", async () => {
  fakeFetch(routes(report({ collected_on: null })));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  expect(await screen.findByText(/didn't find the sample date/)).toBeTruthy();
  const approveButton = screen.getByText("Approve and save values") as HTMLButtonElement;
  expect(approveButton.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText(/Date the sample was taken/), { target: { value: "2026-11-04" } });
  expect(approveButton.disabled).toBe(false);
});

test("a document that isn't a lab report starts with no rows", async () => {
  fakeFetch(routes(report({ is_lab_report: false, results: [], other_tests: [] })));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  expect(await screen.findByText(/isn't a lab report/)).toBeTruthy();
  expect(screen.queryByLabelText("Value 1")).toBeNull();
});

test("a failed reading asks for the values to be typed in", async () => {
  fakeFetch(routes(report({}, "failed")));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  expect(await screen.findByText(/couldn't read this report/)).toBeTruthy();
  expect((screen.getByLabelText("Value 1") as HTMLInputElement).value).toBe("");
});

test("untracked tests are listed, and the API's refusal is shown", async () => {
  const onDone = vi.fn();
  fakeFetch(routes(report({ other_tests: ["SGPT", "ESR"] }), {
    "POST /lab-reports/lr1/approve": { status: 409, body: { detail: "Already recorded for 05 Nov 2026: HbA1c" } },
  }));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={onDone} />);

  expect(await screen.findByText(/not tracked by the app \(not saved\): SGPT, ESR/)).toBeTruthy();
  fireEvent.click(screen.getByText("Approve and save values"));
  expect(await screen.findByText("Already recorded for 05 Nov 2026: HbA1c")).toBeTruthy();
  expect(onDone).not.toHaveBeenCalled();
});

test("another parent's report is refused, whatever the address says", async () => {
  fakeFetch(routes({ ...report(), parent_id: "p2" }));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  expect(await screen.findByText("This lab report isn't theirs")).toBeTruthy();
  expect(screen.queryByText("Approve and save values")).toBeNull();
});

test("one that was already approved can't be approved again", async () => {
  fakeFetch(routes(report({}, "approved")));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={() => {}} />);

  expect(await screen.findByText("This was already approved")).toBeTruthy();
  expect(screen.queryByText("Approve and save values")).toBeNull();
});

test("rejecting saves nothing and returns", async () => {
  const onDone = vi.fn();
  const calls = fakeFetch(routes(report(), { "POST /lab-reports/lr1/reject": { body: report() } }));
  render(<LabReviewScreen reportId="lr1" parentId="p1" onDone={onDone} />);

  fireEvent.click(await screen.findByText("Reject"));
  await waitFor(() => expect(onDone).toHaveBeenCalled());
  expect(calls.some((c) => c.path.endsWith("/approve"))).toBe(false);
});

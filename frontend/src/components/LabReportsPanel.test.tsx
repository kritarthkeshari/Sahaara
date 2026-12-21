import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import LabReportsPanel from "./LabReportsPanel";

beforeEach(() => {
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:report" });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const report = (id: string, status: string, kind = "lab_report") => ({
  id, parent_id: "p1", kind, file_name: `${id}.jpg`, mime_type: "image/jpeg", status,
  created_at: "2026-12-20T10:00:00Z", prompt_version: null, extracted: null, approved_at: null,
});

test("the earner gets a Review button for reports waiting for review", async () => {
  fakeFetch({ "GET /parents/p1/lab-reports": { body: [
    report("a", "needs_review"), report("b", "approved"), report("c", "stored", "other"),
  ] } });
  const onReview = vi.fn();
  render(<LabReportsPanel parentId="p1" isOwner onReview={onReview} />);

  expect(await screen.findByText("Waiting for your review")).toBeTruthy();
  expect(screen.getByText("Stored (not read by the AI)")).toBeTruthy();
  expect(screen.getAllByText("Review")).toHaveLength(1);
  fireEvent.click(screen.getByText("Review"));
  expect(onReview).toHaveBeenCalledWith("a");
});

test("a caregiver sees that the earner checks it, and gets no Review button", async () => {
  fakeFetch({ "GET /parents/p1/lab-reports": { body: [report("a", "needs_review"), report("b", "failed")] } });
  render(<LabReportsPanel parentId="p1" isOwner={false} onReview={() => {}} />);

  expect(await screen.findByText("Waiting for the earner to check it")).toBeTruthy();
  expect(screen.getByText(/the earner will type the values in/)).toBeTruthy();
  expect(screen.queryByText("Review")).toBeNull();
  expect(screen.getByLabelText(/Upload a lab report or document/)).toBeTruthy();
});

test("a lab report photo is uploaded as a form with its kind", async () => {
  const calls = fakeFetch({ "GET /parents/p1/lab-reports": { body: [] },
                            "POST /parents/p1/lab-reports": { status: 202, body: report("d", "uploaded") } });
  render(<LabReportsPanel parentId="p1" isOwner onReview={() => {}} />);
  const input = screen.getByLabelText(/Upload a lab report or document/) as HTMLInputElement;
  expect(input.accept).toBe("image/jpeg,image/png,image/webp"); // the AI reads photos only

  fireEvent.change(input, { target: { files: [new File(["img"], "lab.jpg", { type: "image/jpeg" })] } });

  await vi.waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
  const sent = calls.find((c) => c.method === "POST")!.init.body as FormData;
  expect((sent.get("file") as File).name).toBe("lab.jpg");
  expect(sent.get("kind")).toBe("lab_report");
});

test("another document can be a PDF, and is sent as kind other", async () => {
  const calls = fakeFetch({ "GET /parents/p1/lab-reports": { body: [] },
                            "POST /parents/p1/lab-reports": { status: 202, body: report("e", "stored", "other") } });
  render(<LabReportsPanel parentId="p1" isOwner onReview={() => {}} />);

  fireEvent.change(screen.getByLabelText("What are you uploading?"), { target: { value: "other" } });
  const input = screen.getByLabelText(/Upload a lab report or document/) as HTMLInputElement;
  expect(input.accept).toContain("application/pdf");
  fireEvent.change(input, { target: { files: [new File(["%PDF"], "discharge.pdf", { type: "application/pdf" })] } });

  await vi.waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
  expect((calls.find((c) => c.method === "POST")!.init.body as FormData).get("kind")).toBe("other");
});

test("upload errors are shown", async () => {
  fakeFetch({ "GET /parents/p1/lab-reports": { body: [] },
              "POST /parents/p1/lab-reports": { status: 413, body: { detail: "File is over 10 MB" } } });
  render(<LabReportsPanel parentId="p1" isOwner onReview={() => {}} />);

  fireEvent.change(screen.getByLabelText(/Upload a lab report or document/), {
    target: { files: [new File(["x"], "big.jpg", { type: "image/jpeg" })] },
  });
  expect(await screen.findByText("File is over 10 MB")).toBeTruthy();
});

test("Open shows the file in a new tab", async () => {
  fakeFetch({ "GET /parents/p1/lab-reports": { body: [report("a", "approved")] },
              "GET /lab-reports/a/file": { body: null } });
  const tab = { location: { href: "" }, close: vi.fn() };
  vi.stubGlobal("open", vi.fn(() => tab));
  render(<LabReportsPanel parentId="p1" isOwner onReview={() => {}} />);

  fireEvent.click(await screen.findByText("Open"));
  await vi.waitFor(() => expect(tab.location.href).toBe("blob:report"));
});

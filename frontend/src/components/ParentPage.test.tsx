import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { TelegramOn } from "../telegram";
import { fakeFetch } from "../test/fakeFetch";
import { EMPTY_HISTORY } from "../test/history";
import { LAB_TESTS } from "../test/labTests";
import { NO_REMEDIES } from "../test/remedies";
import type { Parent } from "../types";
import ParentPage from "./ParentPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const parent: Parent = {
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi",
  consent_status: "pending", morning_time: "08:00:00", afternoon_time: "14:00:00",
  night_time: "21:00:00",
};

const rx = (id: string, status: string) => ({
  id, parent_id: "p1", status, created_at: "2026-12-16T10:00:00Z", extracted: null,
});

// What the page and its parts load (the parent hasn't given consent, so no doses).
const PAGE = {
  "GET /parents/p1/medicines": { body: [] },
  "GET /parents/p1/history": { body: EMPTY_HISTORY },
  "GET /parents/p1/remedies": { body: NO_REMEDIES },
  "GET /parents/p1/messages?limit=30": { body: [] },
  "GET /parents/p1/adherence?days=14": { body: [] },
  "GET /parents/p1/stock": { body: [] },
  "GET /parents/p1/lab-reports": { body: [] },
  "GET /parents/p1/lab-results": { body: [] },
  "GET /lab-tests": { body: LAB_TESTS },
  "GET /parents/p1/telegram-link": { body: { url: "https://t.me/b?start=p_x", connected: false } },
};

test("prescriptions waiting for review get a Review button", async () => {
  fakeFetch({ ...PAGE,
              "GET /parents/p1/prescriptions": { body: [rx("a", "needs_review"), rx("b", "approved")] } });
  const onReview = vi.fn();

  render(<ParentPage parent={parent} isOwner onReview={onReview} onReviewLab={() => {}} onBack={() => {}} />);

  expect(await screen.findByText(/Waiting for your review/)).toBeTruthy();
  expect(screen.getAllByText("Review")).toHaveLength(1); // not for the approved one
  fireEvent.click(screen.getByText("Review"));
  expect(onReview).toHaveBeenCalledWith("a");
});

test("a caregiver can upload but the earner reviews", async () => {
  fakeFetch({ ...PAGE, "GET /parents/p1/prescriptions": { body: [rx("a", "needs_review")] } });

  render(<ParentPage parent={parent} isOwner={false} onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />);

  expect(await screen.findByText(/Waiting for the earner to check it/)).toBeTruthy();
  expect(screen.queryByText("Review")).toBeNull();
  expect(screen.getByLabelText(/Upload a prescription photo/)).toBeTruthy();
});

test.each([[false, true, 0], [true, true, 1], [true, false, 0]])(
  "the Start link: Telegram on %s, earner %s, asked for %i times", async (on, isOwner, times) => {
    const calls = fakeFetch({ ...PAGE, "GET /parents/p1/prescriptions": { body: [] } });

    render(
      <TelegramOn.Provider value={on}>
        <ParentPage parent={parent} isOwner={isOwner} onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />
      </TelegramOn.Provider>,
    );
    await screen.findByText("No medicines yet.");

    expect(calls.filter((c) => c.path.endsWith("/telegram-link"))).toHaveLength(times);
  });

test("choosing a photo uploads it as a form", async () => {
  const calls = fakeFetch({ ...PAGE,
                            "GET /parents/p1/prescriptions": { body: [] },
                            "POST /parents/p1/prescriptions": { status: 202, body: rx("c", "uploaded") } });
  render(<ParentPage parent={parent} isOwner onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />);
  await screen.findByText("No medicines yet.");

  const file = new File(["img"], "rx.jpg", { type: "image/jpeg" });
  fireEvent.change(screen.getByLabelText(/Upload a prescription photo/), {
    target: { files: [file] },
  });

  await vi.waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
  const sent = calls.find((c) => c.method === "POST")!.init.body as FormData;
  expect((sent.get("file") as File).name).toBe("rx.jpg");
});

test("the doctor visit sheet opens from the page and goes back, for a caregiver too", async () => {
  fakeFetch({ ...PAGE, "GET /parents/p1/prescriptions": { body: [] } });
  render(<ParentPage parent={parent} isOwner={false} onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />);

  fireEvent.click(await screen.findByText(/Doctor visit sheet/));
  expect(await screen.findByText("Questions for the doctor")).toBeTruthy();
  fireEvent.click(screen.getByText("← Sunita"));
  expect(await screen.findByText("No medicines yet.")).toBeTruthy();
});

test("a new diagnosis in the history has the home remedies checked again", async () => {
  const calls = fakeFetch({ ...PAGE, "GET /parents/p1/prescriptions": { body: [] },
                            "POST /parents/p1/history": { status: 201, body: {} } });
  render(<ParentPage parent={parent} isOwner onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />);
  const checks = () => calls.filter((c) => c.path === "/parents/p1/remedies").length;

  fireEvent.click(await screen.findByText("Add to history"));
  expect(checks()).toBe(1);
  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Constipation" } });
  fireEvent.click(screen.getByText("Save"));

  await vi.waitFor(() => expect(checks()).toBe(2));
});

test("upload errors are shown", async () => {
  fakeFetch({ ...PAGE,
              "GET /parents/p1/prescriptions": { body: [] },
              "POST /parents/p1/prescriptions": { status: 415, body: { detail: "Upload a JPEG, PNG or WebP photo" } } });
  render(<ParentPage parent={parent} isOwner onReview={() => {}} onReviewLab={() => {}} onBack={() => {}} />);
  await screen.findByText("No medicines yet.");

  fireEvent.change(screen.getByLabelText(/Upload a prescription photo/), {
    target: { files: [new File(["x"], "rx.pdf", { type: "application/pdf" })] },
  });

  expect(await screen.findByText("Upload a JPEG, PNG or WebP photo")).toBeTruthy();
});

test("a lab report waiting for review opens the lab review", async () => {
  fakeFetch({ ...PAGE, "GET /parents/p1/prescriptions": { body: [] },
              "GET /parents/p1/lab-reports": { body: [{
                id: "lr1", parent_id: "p1", kind: "lab_report", file_name: "lab.jpg",
                mime_type: "image/jpeg", status: "needs_review", created_at: "2026-12-20T10:00:00Z",
                prompt_version: "lab_v1", extracted: null, approved_at: null }] } });
  const onReviewLab = vi.fn();
  render(<ParentPage parent={parent} isOwner onReview={() => {}} onReviewLab={onReviewLab}
                     onBack={() => {}} />);

  expect(await screen.findByText(/No lab values yet/)).toBeTruthy();
  fireEvent.click(await screen.findByText("Review"));
  expect(onReviewLab).toHaveBeenCalledWith("lr1");
});

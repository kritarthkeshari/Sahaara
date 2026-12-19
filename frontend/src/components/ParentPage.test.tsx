import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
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

test("prescriptions waiting for review get a Review button", async () => {
  fakeFetch({
    "GET /parents/p1/prescriptions": { body: [rx("a", "needs_review"), rx("b", "approved")] },
    "GET /parents/p1/medicines": { body: [] },
    "GET /parents/p1/messages?limit=30": { body: [] },
    "GET /parents/p1/telegram-link": { body: { url: "https://t.me/b?start=p_x", connected: false } },
  });
  const onReview = vi.fn();

  render(<ParentPage parent={parent} onReview={onReview} onBack={() => {}} />);

  expect(await screen.findByText(/Waiting for your review/)).toBeTruthy();
  expect(screen.getAllByText("Review")).toHaveLength(1); // not for the approved one
  fireEvent.click(screen.getByText("Review"));
  expect(onReview).toHaveBeenCalledWith("a");
});

test("choosing a photo uploads it as a form", async () => {
  const calls = fakeFetch({
    "GET /parents/p1/prescriptions": { body: [] },
    "GET /parents/p1/medicines": { body: [] },
    "GET /parents/p1/messages?limit=30": { body: [] },
    "GET /parents/p1/telegram-link": { body: { url: "https://t.me/b?start=p_x", connected: false } },
    "POST /parents/p1/prescriptions": { status: 202, body: rx("c", "uploaded") },
  });
  render(<ParentPage parent={parent} onReview={() => {}} onBack={() => {}} />);
  await screen.findByText("No medicines yet.");

  const file = new File(["img"], "rx.jpg", { type: "image/jpeg" });
  fireEvent.change(screen.getByLabelText(/Upload a prescription photo/), {
    target: { files: [file] },
  });

  await vi.waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
  const sent = calls.find((c) => c.method === "POST")!.init.body as FormData;
  expect((sent.get("file") as File).name).toBe("rx.jpg");
});

test("upload errors are shown", async () => {
  fakeFetch({
    "GET /parents/p1/prescriptions": { body: [] },
    "GET /parents/p1/medicines": { body: [] },
    "GET /parents/p1/messages?limit=30": { body: [] },
    "GET /parents/p1/telegram-link": { body: { url: "https://t.me/b?start=p_x", connected: false } },
    "POST /parents/p1/prescriptions": { status: 415, body: { detail: "Upload a JPEG, PNG or WebP photo" } },
  });
  render(<ParentPage parent={parent} onReview={() => {}} onBack={() => {}} />);
  await screen.findByText("No medicines yet.");

  fireEvent.change(screen.getByLabelText(/Upload a prescription photo/), {
    target: { files: [new File(["x"], "rx.pdf", { type: "application/pdf" })] },
  });

  expect(await screen.findByText("Upload a JPEG, PNG or WebP photo")).toBeTruthy();
});

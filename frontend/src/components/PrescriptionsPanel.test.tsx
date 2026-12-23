import { act, cleanup, fireEvent, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { renderWithLinks } from "../test/app";
import { fakeFetch } from "../test/fakeFetch";
import PrescriptionsPanel from "./PrescriptionsPanel";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const LIST = "GET /parents/p1/prescriptions";
const UPLOAD = "POST /parents/p1/prescriptions";

const rx = (id: string, status: string) => ({
  id, parent_id: "p1", status, created_at: "2026-12-16T10:00:00Z", extracted: null,
});
const show = (isOwner = true) => renderWithLinks(
  <PrescriptionsPanel parentId="p1" isOwner={isOwner} reviewPath="/medicines/prescriptions" />,
);
const choose = (file: File) =>
  fireEvent.change(screen.getByLabelText("Upload a prescription photo"), { target: { files: [file] } });

test("the earner gets a Review link for each one that waits, also when the AI couldn't read it", async () => {
  fakeFetch({ [LIST]: { body: [rx("a", "needs_review"), rx("b", "approved"), rx("c", "failed"), rx("d", "rejected")] } });
  show();

  expect(await screen.findByText("Waiting for your review")).toBeTruthy();
  expect(screen.getAllByRole("link", { name: "Review" }).map((a) => a.getAttribute("href")))
    .toEqual(["/medicines/prescriptions/a", "/medicines/prescriptions/c"]);
});

test("a caregiver can upload one, but only the earner reviews it", async () => {
  fakeFetch({ [LIST]: { body: [rx("a", "needs_review"), rx("c", "failed")] } });
  show(false);

  expect(await screen.findByText("Waiting for the earner to check it")).toBeTruthy();
  expect(screen.getByText(/the earner will type it in/)).toBeTruthy();
  expect(screen.queryByRole("link", { name: "Review" })).toBeNull();
  expect(screen.getByLabelText("Upload a prescription photo")).toBeTruthy();
});

test("a photo is uploaded as a form, and watched until the AI has read it", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let list: unknown[] = [];
  const calls = fakeFetch({ [LIST]: () => ({ body: list }), [UPLOAD]: () => {
    list = [rx("a", "extracting")];
    return { status: 202, body: list[0] };
  } });
  show();

  choose(new File(["img"], "rx.jpg", { type: "image/jpeg" }));

  expect(await screen.findByText("Reading…")).toBeTruthy();
  const sent = calls.find((c) => c.method === "POST")!.init.body as FormData;
  expect((sent.get("file") as File).name).toBe("rx.jpg");

  list = [rx("a", "needs_review")];
  await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
  expect(await screen.findByText("Waiting for your review")).toBeTruthy();

  const checks = calls.length;
  await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
  expect(calls).toHaveLength(checks); // read, so there's nothing to watch any more
});

test("a refused file says why", async () => {
  fakeFetch({ [LIST]: { body: [] },
              [UPLOAD]: { status: 415, body: { detail: "Upload a JPEG, PNG or WebP photo" } } });
  show();

  choose(new File(["x"], "rx.pdf", { type: "application/pdf" }));

  expect(await screen.findByText("Upload a JPEG, PNG or WebP photo")).toBeTruthy();
});

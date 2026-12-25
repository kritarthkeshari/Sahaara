import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import RemindersPaused from "./RemindersPaused";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const LATE = { status: 503, body: { status: "late", last_round_at: "2026-12-19T16:50:00Z" } };
const OK = { body: { status: "ok", last_round_at: "2026-12-19T16:50:00Z" } };

test("shows nothing while the reminders go out", async () => {
  const calls = fakeFetch({ "GET /health/worker": OK });

  const { container } = render(<RemindersPaused />);
  await act(async () => {});

  expect(calls).toHaveLength(1);
  expect(container.textContent).toBe("");
});

test("says since when the reminders have stopped, and what to do", async () => {
  fakeFetch({ "GET /health/worker": LATE });

  render(<RemindersPaused />);

  const notice = await screen.findByRole("alert");
  expect(notice.textContent).toContain("Reminders have stopped");
  expect(notice.textContent).toContain("last looked for due reminders at 19 Dec, 22:20");
  expect(notice.textContent).toContain("please check on the medicines yourself");
});

test("a worker that never ran says so", async () => {
  fakeFetch({ "GET /health/worker": { status: 503, body: { status: "late", last_round_at: null } } });

  render(<RemindersPaused />);

  expect((await screen.findByRole("alert")).textContent).toContain("hasn't started looking");
});

test("checks every minute, and goes away once the reminders are back", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let answer: typeof LATE | typeof OK = LATE;
  fakeFetch({ "GET /health/worker": () => answer });
  render(<RemindersPaused />);
  await screen.findByRole("alert");

  answer = OK;
  await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });

  expect(screen.queryByRole("alert")).toBeNull();
});

test("no answer at all is no reason to worry the family", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));

  const { container } = render(<RemindersPaused />);
  await act(async () => {});

  expect(container.textContent).toBe("");
});

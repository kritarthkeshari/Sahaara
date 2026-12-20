import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { DoseEvent, Parent } from "../types";
import ParentCard, { summarise } from "./ParentCard";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const parent = (consent: string): Parent => ({
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: consent,
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
});

const dose = (status: DoseEvent["status"]): DoseEvent => ({
  id: status, medicine_name: "Amlodipine", strength: "5 mg", slot: "morning",
  scheduled_at: "2026-12-17T02:30:00Z", status, reminded_at: null, followed_up_at: null, resolved_at: null,
  confirmed_via: null,
});

test("summary counts each kind of dose", () => {
  expect(summarise([dose("taken"), dose("taken"), dose("reminded"), dose("unconfirmed"),
                    dose("not_taken"), dose("scheduled")]))
    .toEqual({ taken: 2, waiting: 1, missed: 2, upcoming: 1 });
});

test("shows today's numbers and opens the parent", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { body: [dose("taken"), dose("scheduled")] } });
  const onOpen = vi.fn();

  render(<ParentCard parent={parent("granted")} onOpen={onOpen} />);

  expect(screen.getByText("Reminders on")).toBeTruthy();
  await vi.waitFor(() =>
    expect(screen.getByText("taken").previousSibling?.textContent).toBe("1"));
  fireEvent.click(screen.getByText("Sunita"));
  expect(onOpen).toHaveBeenCalled();
});

test("before consent: no numbers and no API call", () => {
  const calls = fakeFetch({});

  render(<ParentCard parent={parent("pending")} onOpen={() => {}} />);

  expect(screen.getByText("Waiting for consent")).toBeTruthy();
  expect(screen.queryByLabelText("Today")).toBeNull();
  expect(calls).toHaveLength(0);
});

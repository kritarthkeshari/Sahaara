import { cleanup, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { renderWithLinks } from "../test/app";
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

const show = (consent: string) =>
  renderWithLinks(<ParentCard parent={parent(consent)} to="/family/f1/parents/p1" />);
const link = (name: string) => screen.getByRole("link", { name }).getAttribute("href");

test("shows today's numbers and leads to the parent's records", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { body: [dose("taken"), dose("scheduled")] } });

  show("granted");

  expect(screen.getByText("Reminders on")).toBeTruthy();
  await waitFor(() =>
    expect(screen.getByText("taken").previousSibling?.textContent).toBe("1"));
  expect(screen.getByText("1 of 2 doses taken today")).toBeTruthy();
  expect(link("Sunita")).toBe("/family/f1/parents/p1");
  expect(link("Lab results")).toBe("/family/f1/parents/p1/labs");
});

test("before consent: no numbers and no API call", () => {
  const calls = fakeFetch({});

  show("pending");

  expect(screen.getByText("Waiting for consent")).toBeTruthy();
  expect(screen.getByText("Nothing is sent until they say yes.")).toBeTruthy();
  expect(screen.queryByLabelText("Today")).toBeNull();
  expect(calls).toHaveLength(0);
});

test("until the doses are loaded it shows dashes, not zeros", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { status: 500, body: { detail: "Server error" } } });

  show("granted");

  expect(screen.getAllByText("–")).toHaveLength(4);
});

import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { DoseEvent, Parent } from "../types";
import TodayDoses, { canConfirm } from "./TodayDoses";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const parent = (consent: string): Parent => ({
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: consent,
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
});

const dose = (over: Partial<DoseEvent>): DoseEvent => ({
  id: "d1", medicine_name: "Amlodipine", strength: "5 mg", slot: "morning",
  scheduled_at: "2026-12-17T02:30:00Z", status: "scheduled", reminded_at: null,
  followed_up_at: null, resolved_at: null, confirmed_via: null, ...over,
});

test("a dose can be marked taken from an hour before its time, like the API allows", () => {
  const now = new Date("2026-12-17T02:00:00Z"); // 07:30 in India
  expect(canConfirm(dose({ scheduled_at: "2026-12-17T02:30:00Z" }), now)).toBe(true); // in 30 min
  expect(canConfirm(dose({ scheduled_at: "2026-12-17T03:30:00Z" }), now)).toBe(false); // in 90 min
  expect(canConfirm(dose({ status: "unconfirmed" }), now)).toBe(true);
  expect(canConfirm(dose({ status: "skipped" }), now)).toBe(true);
  expect(canConfirm(dose({ status: "not_taken" }), now)).toBe(false);
  expect(canConfirm(dose({ status: "taken" }), now)).toBe(false);
});

test("lists today's doses with a plain-language status and who confirmed", async () => {
  fakeFetch({
    "GET /parents/p1/dose-events": {
      body: [
        dose({ id: "a", status: "taken", confirmed_via: "web_caregiver" }),
        dose({ id: "b", status: "unconfirmed", medicine_name: "Metformin", strength: "500 mg" }),
        dose({ id: "c", scheduled_at: "2099-12-17T15:30:00Z", slot: "night" }),
        dose({ id: "d", status: "taken", confirmed_via: "web_chat", medicine_name: "Calcium" }),
      ],
    },
  });

  render(<TodayDoses parent={parent("granted")} />);

  expect(await screen.findByText("No reply (family alerted)")).toBeTruthy();
  expect(screen.getAllByText("Taken")).toHaveLength(2);
  expect(screen.getByText("by the caregiver")).toBeTruthy();
  expect(screen.getByText("by replying to the reminder")).toBeTruthy();
  expect(screen.getByText("Upcoming")).toBeTruthy();
  expect(screen.getByText("21:00")).toBeTruthy();
  expect(screen.queryByRole("button")).toBeNull(); // read-only without a confirmLabel
});

test("the board has a column for each time of day, also for an empty one", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { body: [
    dose({ id: "a" }),
    dose({ id: "b", medicine_name: "Metformin", strength: "500 mg" }),
    dose({ id: "c", slot: "night", scheduled_at: "2099-12-17T15:30:00Z", medicine_name: "Atorvastatin" }),
  ] } });

  render(<TodayDoses parent={parent("granted")} />);

  const column = async (name: string) => within(await screen.findByRole("region", { name }));
  expect((await column("Morning")).getAllByRole("listitem")).toHaveLength(2);
  expect((await column("Afternoon")).getByText("Nothing to take.")).toBeTruthy();
  expect((await column("Night")).getByText("Atorvastatin 5 mg")).toBeTruthy();
});

test("with a confirm label, due doses get a button that marks them taken", async () => {
  const calls = fakeFetch({
    "GET /parents/p1/dose-events": {
      body: [
        dose({ id: "a", status: "unconfirmed" }),
        dose({ id: "b", scheduled_at: "2099-12-17T15:30:00Z", slot: "night" }), // far ahead
      ],
    },
    "POST /dose-events/a/confirm": {
      body: dose({ id: "a", status: "taken", confirmed_via: "web_caregiver" }),
    },
  });
  render(<TodayDoses parent={parent("granted")} confirmLabel="I gave it" />);

  const buttons = await screen.findAllByText("I gave it");
  expect(buttons).toHaveLength(1); // not for the dose that isn't due yet
  fireEvent.click(buttons[0]);

  expect(await screen.findByText("by the caregiver")).toBeTruthy();
  expect(calls.some((c) => c.method === "POST" && c.path === "/dose-events/a/confirm")).toBe(true);
  expect(screen.queryByText("I gave it")).toBeNull();
});

test("a refused confirmation says why and keeps the list", async () => {
  fakeFetch({
    "GET /parents/p1/dose-events": { body: [dose({ id: "a", status: "reminded" })] },
    "POST /dose-events/a/confirm": { status: 409, body: { detail: "This dose isn't due yet" } },
  });
  render(<TodayDoses parent={parent("granted")} confirmLabel="Mark taken" />);

  fireEvent.click(await screen.findByText("Mark taken"));

  expect(await screen.findByText("This dose isn't due yet")).toBeTruthy();
  expect(screen.getByText("Amlodipine 5 mg")).toBeTruthy();
});

test("explains that nothing is sent before consent, without calling the API", () => {
  const calls = fakeFetch({});

  render(<TodayDoses parent={parent("pending")} />);

  expect(screen.getByRole("status").textContent).toMatch(/taps "हाँ · Yes" on their own/);
  expect(calls).toHaveLength(0);
});

test("an empty day says so", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { body: [] } });

  render(<TodayDoses parent={parent("granted")} />);

  expect(await screen.findByText("No doses today.")).toBeTruthy();
});

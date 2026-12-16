import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { DoseEvent, Parent } from "../types";
import TodayDoses, { doseTime } from "./TodayDoses";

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
  followed_up_at: null, ...over,
});

test("times are shown in India time", () => {
  expect(doseTime("2026-12-17T02:30:00Z")).toBe("08:00");
  expect(doseTime("2026-12-17T15:30:00Z")).toBe("21:00");
});

test("lists today's doses with a plain-language status", async () => {
  fakeFetch({
    "GET /parents/p1/dose-events": {
      body: [
        dose({ id: "a", status: "taken" }),
        dose({ id: "b", status: "unconfirmed", medicine_name: "Metformin", strength: "500 mg" }),
        dose({ id: "c", scheduled_at: "2026-12-17T15:30:00Z", slot: "night" }),
      ],
    },
  });

  render(<TodayDoses parent={parent("granted")} />);

  expect(await screen.findByText("No reply (family alerted)")).toBeTruthy();
  expect(screen.getByText("Taken")).toBeTruthy();
  expect(screen.getByText("Upcoming")).toBeTruthy();
  expect(screen.getByText("21:00")).toBeTruthy();
});

test("explains that nothing is sent before consent, without calling the API", () => {
  const calls = fakeFetch({});

  render(<TodayDoses parent={parent("pending")} />);

  expect(screen.getByRole("status").textContent).toMatch(/replies "Yes"/);
  expect(calls).toHaveLength(0);
});

test("an empty day says so", async () => {
  fakeFetch({ "GET /parents/p1/dose-events": { body: [] } });

  render(<TodayDoses parent={parent("granted")} />);

  expect(await screen.findByText("No doses today.")).toBeTruthy();
});

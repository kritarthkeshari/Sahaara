import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { AdherenceDay } from "../types";
import AdherenceChart, { axisTop, dayLabel, describe, summary } from "./AdherenceChart";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const day = (date: string, taken: number, missed = 0, not_sent = 0, pending = 0): AdherenceDay =>
  ({ day: date, taken, missed, not_sent, pending });

const DAYS = [day("2026-12-18", 3, 1), day("2026-12-19", 2, 1, 1), day("2026-12-20", 1, 0, 0, 3)];

test("the taken share counts only doses whose time has come", () => {
  // due = 6 taken + 2 missed + 1 not sent; the 3 still to come don't count yet
  expect(summary(DAYS)).toEqual({ taken: 6, missed: 2, notSent: 1, due: 9, percent: 67 });
  expect(summary([day("2026-12-20", 0, 0, 0, 4)]).percent).toBeNull();
});

test("the axis goes up to the busiest day, rounded up to an even number", () => {
  expect(axisTop(DAYS)).toBe(4);
  expect(axisTop([day("2026-12-20", 5)])).toBe(6);
  expect(axisTop([day("2026-12-20", 0)])).toBe(2);
});

test("days are labelled without shifting the date", () => {
  expect(dayLabel("2026-12-20")).toBe("Sun 20 Dec");
  expect(describe(DAYS[0])).toBe(
    "Fri 18 Dec: 3 taken, 1 missed, 0 reminder not sent, 0 still to come",
  );
});

test("draws one column per day, with the counts in its label and in a table", async () => {
  fakeFetch({ "GET /parents/p1/adherence?days=14": { body: DAYS } });

  render(<AdherenceChart parentId="p1" />);

  expect(await screen.findByText("67%")).toBeTruthy();
  expect(screen.getByText("taken (6 of 9 due)")).toBeTruthy();
  const columns = screen.getAllByLabelText(/taken, .* missed/);
  expect(columns).toHaveLength(3);
  expect(columns[1].getAttribute("aria-label")).toBe(
    "Sat 19 Dec: 2 taken, 1 missed, 1 reminder not sent, 0 still to come",
  );
  expect(screen.getByText("Today")).toBeTruthy(); // the last column
  expect(screen.getByText("Show as a table")).toBeTruthy();
  // 3 of 4 doses on the busiest day: the taken part is 3/4 of the axis
  const taken = columns[0].querySelector(".seg.seg-taken") as HTMLElement;
  expect(taken.style.height).toBe("75%");
  expect(columns[0].querySelector(".seg.seg-pending")).toBeNull(); // zero draws nothing
});

test("says so when there are no doses yet", async () => {
  fakeFetch({ "GET /parents/p1/adherence?days=14": { body: [day("2026-12-20", 0)] } });

  render(<AdherenceChart parentId="p1" />);

  expect(await screen.findByText("No doses in the last 14 days yet.")).toBeTruthy();
});

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import { EMPTY_HISTORY, HISTORY } from "../test/history";
import ParentHistory from "./ParentHistory";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const GET = "GET /parents/p1/history";
const open = () => fireEvent.click(screen.getByRole("button", { name: /My medical history/ }));

test("loads only after a tap, shows the history, and closes again", async () => {
  const calls = fakeFetch({ [GET]: { body: HISTORY } });
  render(<ParentHistory parentId="p1" />);
  expect(calls).toHaveLength(0);

  open();
  expect(await screen.findByText("Penicillin")).toBeTruthy();
  expect(screen.getByText("B+")).toBeTruthy();
  expect(screen.getByText(/0571-2400000/).getAttribute("href")).toBe("tel:05712400000");
  expect(screen.getByText("2015 से · since 2015")).toBeTruthy();
  expect(screen.getByText("Jun 2015 से · since Jun 2015 · Type 2 diabetes")).toBeTruthy();
  expect(screen.getByText("Mar 2021 · Left eye")).toBeTruthy();
  expect(screen.getByText("2018 – 2019 · Dry cough")).toBeTruthy();

  // Read-only: Close is the only button.
  expect(screen.getAllByRole("button")).toHaveLength(1);
  fireEvent.click(screen.getByText("बंद करें · Close"));
  expect(screen.queryByText("Penicillin")).toBeNull();
});

test("a stopped medicine isn't listed as taken now", async () => {
  const stopped = { ...HISTORY.medicines[0], active: false, end_date: "2026-12-20" };
  fakeFetch({ [GET]: { body: { ...HISTORY, medicines: [stopped] } } });
  render(<ParentHistory parentId="p1" />);
  open();
  expect(await screen.findByText("कोई दवाई नहीं · None")).toBeTruthy();
  expect(screen.queryByText("Metformin 500 mg")).toBeNull();
});

test("no recorded allergy isn't shown as having none", async () => {
  fakeFetch({ [GET]: { body: EMPTY_HISTORY } });
  render(<ParentHistory parentId="p1" />);
  open();
  expect(await screen.findByText(/None recorded. If you have one, tell the doctor/)).toBeTruthy();
});

test("a failed load says so and can be tried again", async () => {
  fakeFetch({ [GET]: { status: 500, body: { detail: "Server error" } } });
  render(<ParentHistory parentId="p1" />);
  open();
  expect((await screen.findByRole("alert")).textContent).toBe("Server error");
  expect((screen.getByRole("button") as HTMLButtonElement).disabled).toBe(false);
});

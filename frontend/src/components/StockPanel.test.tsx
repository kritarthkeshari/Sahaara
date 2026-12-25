import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { Stock } from "../types";
import StockPanel, { daysText, units } from "./StockPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const stock = (over: Partial<Stock>): Stock => ({
  medicine_id: "m1", name: "Amlodipine", strength: "5 mg", tracked: true, units_left: 10,
  units_used: 5, units_per_dose: 1, units_per_dose_assumed: false, daily_use: 1, days_left: 10,
  runs_out_on: "2026-12-30", last_refill_at: "2026-12-15T04:00:00Z", ...over,
});

test("numbers and days read naturally", () => {
  expect(units(12)).toBe("12");
  expect(units(12.5)).toBe("12.5");
  expect(daysText(stock({ days_left: 1 }))).toBe("about 1 day left");
  expect(daysText(stock({ days_left: 0 }))).toBe("runs out today");
  expect(daysText(stock({ days_left: null }))).toBe("no daily dose to count from");
});

test("shows what's left as a meter, and warns at 3 days or less", async () => {
  fakeFetch({
    "GET /parents/p1/stock": {
      body: [
        stock({}),
        stock({ medicine_id: "m2", name: "Metformin", strength: "500 mg", units_left: 2,
                units_used: 28, days_left: 1, runs_out_on: "2026-12-21" }),
      ],
    },
  });

  render(<StockPanel parentId="p1" canEdit={false} />);

  expect(await screen.findByText(/10 left · about 10 days left/)).toBeTruthy();
  expect(screen.getByText(/runs out about 30 Dec/)).toBeTruthy();
  const meters = screen.getAllByRole("meter");
  expect((meters[0].firstChild as HTMLElement).style.width).toBe(`${(10 / 15) * 100}%`);
  expect(screen.getAllByText("Low")).toHaveLength(1); // only Metformin
  expect((meters[1].firstChild as HTMLElement).className).toMatch(/low/);
  expect(screen.queryByText("Add refill")).toBeNull(); // read-only without canEdit
});

test("an untracked medicine and an assumed dose say so", async () => {
  fakeFetch({
    "GET /parents/p1/stock": {
      body: [stock({ tracked: false, units_left: null, units_used: null, days_left: null,
                     runs_out_on: null, units_per_dose_assumed: true })],
    },
  });

  render(<StockPanel parentId="p1" canEdit />);

  expect(await screen.findByText(/Not tracked yet/)).toBeTruthy();
  expect(screen.getByText(/1 per dose assumed/)).toBeTruthy();
  expect(screen.queryByRole("meter")).toBeNull();
});

test("a refill is recorded and the stock reloads", async () => {
  let left = 2;
  const calls = fakeFetch({
    "GET /parents/p1/stock": () => ({ body: [stock({ units_left: left, days_left: left })] }),
    "POST /medicines/m1/refills": () => {
      left += 30;
      return { status: 201, body: {} };
    },
  });
  render(<StockPanel parentId="p1" canEdit />);
  await screen.findByText(/2 left/);

  fireEvent.change(screen.getByLabelText("Tablets"), { target: { value: "30" } });
  fireEvent.click(screen.getByText("Add refill"));

  expect(await screen.findByText(/32 left/)).toBeTruthy();
  const post = calls.find((c) => c.method === "POST")!;
  expect(JSON.parse(post.init.body as string)).toEqual({ units: 30 });
});

test("a refill can't be sent twice by pressing twice", async () => {
  const calls = fakeFetch({
    "GET /parents/p1/stock": { body: [stock({})] },
    "POST /medicines/m1/refills": { status: 201, body: {} },
  });
  render(<StockPanel parentId="p1" canEdit />);
  await screen.findByText(/10 left/);
  fireEvent.change(screen.getByLabelText("Tablets"), { target: { value: "30" } });

  fireEvent.click(screen.getByText("Add refill"));
  expect((screen.getByText("Add refill") as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByText("Set count") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByText("Add refill"));

  await waitFor(() => expect((screen.getByLabelText("Tablets") as HTMLInputElement).value).toBe(""));
  expect(calls.filter((c) => c.method === "POST")).toHaveLength(1);
});

test("a count sets the number left, and the API's error is shown", async () => {
  const calls = fakeFetch({
    "GET /parents/p1/stock": { body: [stock({})] },
    "POST /medicines/m1/stock-count": {
      status: 422, body: { detail: [{ msg: "Input should be less than or equal to 1000" }] },
    },
  });
  render(<StockPanel parentId="p1" canEdit />);
  await screen.findByText(/10 left/);

  fireEvent.change(screen.getByLabelText("Tablets"), { target: { value: "5000" } });
  fireEvent.click(screen.getByText("Set count"));

  expect(await screen.findByText("Input should be less than or equal to 1000")).toBeTruthy();
  expect(calls.some((c) => c.path === "/medicines/m1/stock-count")).toBe(true);
});

test("a refill needs a number above zero", async () => {
  fakeFetch({ "GET /parents/p1/stock": { body: [stock({})] } });
  render(<StockPanel parentId="p1" canEdit />);
  await screen.findByText(/10 left/);

  expect((screen.getByText("Add refill") as HTMLButtonElement).disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("Tablets"), { target: { value: "0" } });
  expect((screen.getByText("Add refill") as HTMLButtonElement).disabled).toBe(true);
  expect((screen.getByText("Set count") as HTMLButtonElement).disabled).toBe(false); // 0 is a valid count
});

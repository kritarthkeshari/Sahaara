import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { Alert, Parent } from "../types";
import { ALERTS_CHANGED } from "../alerts";
import AlertsPanel from "./AlertsPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const parents: Parent[] = [{
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: "granted",
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
}];

const missed: Alert = {
  id: "a1", parent_id: "p1", kind: "missed_dose", status: "open",
  details: { medicines: ["Amlodipine 5 mg", "Metformin 500 mg"], local_time: "08:00" },
  created_at: "2026-12-17T04:00:00Z", acknowledged_at: null, resolution: null,
};

test("acknowledging calls the API and reloads the list", async () => {
  let open = [missed];
  const calls = fakeFetch({
    "GET /families/f1/alerts?only_open=true": () => ({ body: open }),
    "POST /alerts/a1/acknowledge": () => {
      open = [];
      return { body: { ...missed, status: "acknowledged" } };
    },
  });
  render(<AlertsPanel familyId="f1" parents={parents} />);

  fireEvent.click(await screen.findByText("I've seen it"));

  await waitFor(() => expect(screen.queryByText(/Missed dose/)).toBeNull());
  expect(calls.some((c) => c.method === "POST" && c.path === "/alerts/a1/acknowledge")).toBe(true);
});

test("reloads at once when the SOS alarm says an alert changed", async () => {
  const calls = fakeFetch({ "GET /families/f1/alerts?only_open=true": { body: [] } });
  render(<AlertsPanel familyId="f1" parents={parents} />);
  await waitFor(() => expect(calls).toHaveLength(1));

  window.dispatchEvent(new Event(ALERTS_CHANGED));

  await waitFor(() => expect(calls).toHaveLength(2));
});

test("shows nothing when there are no open alerts", async () => {
  const calls = fakeFetch({ "GET /families/f1/alerts?only_open=true": { body: [] } });

  const { container } = render(<AlertsPanel familyId="f1" parents={parents} />);

  await waitFor(() => expect(calls).toHaveLength(1));
  expect(container.textContent).toBe("");
});

test("the Alerts page says so instead", async () => {
  fakeFetch({ "GET /families/f1/alerts?only_open=true": { body: [] } });

  render(<AlertsPanel familyId="f1" parents={parents} whenEmpty={<p>No open alerts</p>} />);

  expect(await screen.findByText("No open alerts")).toBeTruthy();
});

test("a failed load is said, not shown as no alerts", async () => {
  fakeFetch({ "GET /families/f1/alerts?only_open=true": { status: 500, body: { detail: "Try again later" } } });

  render(<AlertsPanel familyId="f1" parents={parents} whenEmpty={<p>No open alerts</p>} />);

  expect(await screen.findByText("Try again later")).toBeTruthy();
  expect(screen.queryByText("No open alerts")).toBeNull();
});

test("an SOS shows the parent's message so the family can act", async () => {
  const sos: Alert = { ...missed, id: "a2", kind: "sos", details: { text: "seene mein dard hai" } };
  fakeFetch({ "GET /families/f1/alerts?only_open=true": { body: [sos] } });

  render(<AlertsPanel familyId="f1" parents={parents} />);

  expect(await screen.findByText("seene mein dard hai")).toBeTruthy();
  expect(screen.getByText("SOS: Sunita").closest("li")?.className).toMatch(/sos/);
});

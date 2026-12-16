// Health footer: shows the API and database status from /api/v1/health.
// fetch is replaced with a fake, so no server is needed.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import HealthStatus from "./HealthStatus";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function fakeFetch(body: unknown) {
  return vi.fn().mockResolvedValue({ json: () => Promise.resolve(body) });
}

test("shows a loading message first", () => {
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {}))); // never answers
  render(<HealthStatus />);
  expect(screen.getByText("Checking…")).toBeTruthy();
});

test("calls the health endpoint and shows the API and database status", async () => {
  const fetchMock = fakeFetch({ status: "ok", database: true });
  vi.stubGlobal("fetch", fetchMock);

  render(<HealthStatus />);

  expect(await screen.findByText("API: ok · Database: up")).toBeTruthy();
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/health");
});

test("shows the database as down when the API reports it", async () => {
  vi.stubGlobal("fetch", fakeFetch({ status: "degraded", database: false }));

  render(<HealthStatus />);

  expect(await screen.findByText("API: degraded · Database: down")).toBeTruthy();
});

test("shows an error when the API can't be reached", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("network down")));

  render(<HealthStatus />);

  expect(await screen.findByText("Can't reach the API")).toBeTruthy();
});

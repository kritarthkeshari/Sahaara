import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App, { DEMO_PHONE } from "./App";
import { setDevPhone } from "./api";
import { fakeFetch } from "./test/fakeFetch";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setDevPhone(null);
});

const health = { "GET /health": { body: { status: "ok", database: true } } };

test("asks to sign in first, then loads the family", async () => {
  const calls = fakeFetch({ ...health, "GET /families": { body: [] } });

  render(<App />);
  fireEvent.change(screen.getByLabelText("Your phone"), { target: { value: "+919800000001" } });
  fireEvent.click(screen.getByText("Continue"));

  expect(await screen.findByText("Set up your family")).toBeTruthy();
  const familiesCall = calls.find((c) => c.path === "/families")!;
  expect((familiesCall.init.headers as Record<string, string>)["X-Dev-User"]).toBe("+919800000001");
});

test("signing out goes back to the sign-in screen", async () => {
  fakeFetch({ ...health, "GET /families": { body: [] } });
  setDevPhone("+919800000001");

  render(<App />);
  await screen.findByText("Set up your family");
  fireEvent.click(screen.getByText("Sign out"));

  expect(screen.getByText("Sign in")).toBeTruthy();
});

test("the demo account button signs in with the synthetic demo number", async () => {
  const calls = fakeFetch({ ...health, "GET /families": { body: [] } });

  render(<App />);
  fireEvent.click(screen.getByText(/Use the demo account/));

  await screen.findByText("Set up your family");
  const familiesCall = calls.find((c) => c.path === "/families")!;
  expect((familiesCall.init.headers as Record<string, string>)["X-Dev-User"]).toBe(DEMO_PHONE);
});

test("the Ops tab opens the ops page", async () => {
  fakeFetch({ ...health, "GET /families": { body: [] },
              "GET /ops/metrics": { status: 403, body: { detail: "Only a family owner can see this" } } });
  setDevPhone(DEMO_PHONE);

  render(<App />);
  await screen.findByText("Set up your family");
  fireEvent.click(screen.getByText("Ops"));

  expect(await screen.findByText("Only a family owner can see this")).toBeTruthy();
});

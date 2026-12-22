import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App, { DEMO_LOGINS } from "./App";
import { setDevPhone } from "./api";
import { fakeFetch, type Recorded } from "./test/fakeFetch";
import type { Family, Role } from "./types";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setDevPhone(null);
});

const health = { "GET /health": { body: { status: "ok", database: true } } };

const earner: Role = { role: "earner", family_id: "f1", family_name: "Test family",
                       parent_id: null, parent_name: null };
const caregiver: Role = { ...earner, role: "caregiver" };
const parentRole: Role = { role: "parent", family_id: "f1", family_name: "Test family",
                           parent_id: "p1", parent_name: "Sunita" };

const me = (roles: Role[], telegram = false) => ({
  "GET /me": { body: { user_id: "u1", phone: "+919800000001", roles, telegram } },
});

const family = (role: string): Family => ({ id: "f1", name: "Test family", role, parents: [] });

// Everything the family dashboard loads, plus the SOS alarm's check.
const dashboard = (role: string) => ({
  "GET /families": { body: [family(role)] },
  "GET /families/f1/alerts?only_open=true": { body: [] },
  "GET /families/f1/members": { body: [] },
  "GET /me/alarms": { body: [] },
  "GET /chat/unopened?role=earner&family_id=f1": { body: { count: 0 } },
  "GET /chat/unopened?role=caregiver&family_id=f1": { body: { count: 0 } },
});

const parentScreen = {
  "GET /parents/p1": {
    body: { id: "p1", name: "Sunita", phone: "+919800000002", language: "hi",
            consent_status: "pending", morning_time: "08:00:00", afternoon_time: "14:00:00",
            night_time: "21:00:00" },
  },
  "GET /chat/messages?role=parent&family_id=f1": { body: [] },
};

const loginHeader = (calls: Recorded[], path: string) =>
  (calls.find((c) => c.path === path)!.init.headers as Record<string, string>)["X-Dev-User"];

test("asks to sign in first; a login with no family is asked to create one", async () => {
  const calls = fakeFetch({ ...health, ...me([]), "GET /families": { body: [] } });

  render(<App />);
  fireEvent.change(screen.getByLabelText("Your phone"), { target: { value: "+919800000005" } });
  fireEvent.click(screen.getByText("Continue"));

  expect(await screen.findByText("Set up your family")).toBeTruthy();
  expect(loginHeader(calls, "/me")).toBe("+919800000005");
});

test("each demo login signs in with its synthetic number", async () => {
  expect(DEMO_LOGINS.map((d) => d.role)).toEqual(["earner", "caregiver", "parent"]);
  const calls = fakeFetch({ ...health, ...me([caregiver]), ...dashboard("caregiver") });

  render(<App />);
  fireEvent.click(screen.getByRole("button", { name: /Demo caregiver/ }));

  expect(await screen.findByText("Test family")).toBeTruthy();
  expect(loginHeader(calls, "/me")).toBe("+919800000003");
});

test("an earner gets the family dashboard, the Ops tab and the SOS alarm check", async () => {
  const calls = fakeFetch({
    ...health, ...me([earner]), ...dashboard("owner"),
    "GET /ops/metrics": { status: 403, body: { detail: "Only a family owner can see this" } },
  });
  setDevPhone(DEMO_LOGINS[0].phone);

  render(<App />);

  expect(await screen.findByText("Add a parent")).toBeTruthy();
  expect(screen.getByText(/Earner \(family owner\) · Test family/)).toBeTruthy();
  await vi.waitFor(() => expect(calls.some((c) => c.path === "/me/alarms")).toBe(true));
  fireEvent.click(screen.getByText("Ops"));
  expect(await screen.findByText("Only a family owner can see this")).toBeTruthy();
});

test("a caregiver gets the dashboard without the earner-only parts", async () => {
  fakeFetch({ ...health, ...me([caregiver]), ...dashboard("caregiver") });
  setDevPhone(DEMO_LOGINS[1].phone);

  render(<App />);

  expect(await screen.findByText("Test family")).toBeTruthy();
  expect(screen.queryByText("Ops")).toBeNull();
  expect(screen.queryByText("Add a parent")).toBeNull();
});

test("Telegram shows only when the server says it's on", async () => {
  const link = { "GET /families/f1/telegram-link": { body: { url: "https://t.me/b", connected: true } } };
  setDevPhone(DEMO_LOGINS[0].phone);
  let calls = fakeFetch({ ...health, ...me([earner]), ...dashboard("owner"), ...link });
  const { container } = render(<App />);
  await screen.findByText("Family members");
  expect(container.textContent).not.toMatch(/telegram/i);
  expect(calls.some((c) => c.path.endsWith("/telegram-link"))).toBe(false);
  cleanup();

  calls = fakeFetch({ ...health, ...me([earner], true), ...dashboard("owner"), ...link });
  render(<App />);
  expect(await screen.findByText("Telegram connected")).toBeTruthy();
});

test("a parent gets their own screen, and no family alarm", async () => {
  const calls = fakeFetch({ ...health, ...me([parentRole]), ...parentScreen });
  setDevPhone(DEMO_LOGINS[2].phone);

  render(<App />);

  expect(await screen.findByText("नमस्ते, Sunita 🙏")).toBeTruthy();
  expect(calls.some((c) => c.path === "/me/alarms")).toBe(false);
  expect(calls.some((c) => c.path === "/families")).toBe(false);
});

test("several roles show a picker, and Switch role goes back to it", async () => {
  fakeFetch({ ...health, ...me([earner, parentRole]), ...dashboard("owner"), ...parentScreen });
  setDevPhone(DEMO_LOGINS[0].phone);

  render(<App />);
  expect(await screen.findByText("Continue as")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /^Parent/ }));
  expect(await screen.findByText("नमस्ते, Sunita 🙏")).toBeTruthy();

  fireEvent.click(screen.getByText("Switch role"));

  expect(screen.getByText("Continue as")).toBeTruthy();
});

test("signing out goes back to the sign-in screen", async () => {
  fakeFetch({ ...health, ...me([]), "GET /families": { body: [] } });
  setDevPhone(DEMO_LOGINS[0].phone);

  render(<App />);
  await screen.findByText("Set up your family");
  fireEvent.click(screen.getByText("Sign out"));

  expect(screen.getByText("Sign in")).toBeTruthy();
});

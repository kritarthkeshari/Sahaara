import { cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { vi } from "vitest";
import { resetSound } from "../alarmSound";
import { setDevPhone } from "../api";
import App from "../App";
import type { Alarm, Alert, Family, Me, Parent, Role } from "../types";
import { FakeAudioContext } from "./fakeAudio";
import { fakeFetch, type Recorded } from "./fakeFetch";
import { EMPTY_HISTORY } from "./history";
import { LAB_TESTS } from "./labTests";
import { NO_REMEDIES } from "./remedies";

// Opens the whole app at an address, the way a browser would: the real routes, layouts and
// pages, with a fake API behind them. Everyone here is made up.

export const SUNITA: Parent = {
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: "granted",
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
};

export const FAMILY: Family = { id: "f1", name: "Test family", role: "owner", parents: [SUNITA] };

export const EARNER: Role = {
  role: "earner", family_id: "f1", family_name: "Test family", parent_id: null, parent_name: null,
};
export const CAREGIVER: Role = { ...EARNER, role: "caregiver" };
export const PARENT: Role = { ...EARNER, role: "parent", parent_id: "p1", parent_name: "Sunita" };

export const MISSED_DOSE: Alert = {
  id: "a1", parent_id: "p1", kind: "missed_dose", status: "open",
  details: { medicines: ["Amlodipine 5 mg"], local_time: "08:00" },
  created_at: "2026-12-17T04:00:00Z", acknowledged_at: null, resolution: null,
};

export const SOS: Alarm = {
  id: "s1", family_id: "f1", parent_id: "p1", parent_name: "Sunita", text: "", source: "web_button",
  created_at: "2026-12-17T04:00:00Z", again: [], notify_count: 0, contacts: [], deliveries: [],
};

export const me = (roles: Role[], telegram = false): Me =>
  ({ user_id: "u1", phone: "+919800000001", roles, telegram });

type Routes = Parameters<typeof fakeFetch>[0];

// What the pages load while there is nothing in the records. A test gives its own answer
// for what it's about.
const EMPTY: Routes = {
  "GET /health": { body: { status: "ok", database: true } },
  "GET /health/worker": { body: { status: "ok", last_round_at: "2026-12-17T04:00:00Z" } },
  "GET /families": { body: [FAMILY] },
  "GET /families/f1/alerts?only_open=true": { body: [] },
  "GET /families/f1/alerts": { body: [] },
  "GET /families/f1/members": { body: [] },
  "GET /me/alarms": { body: [] },
  "GET /chat/unopened?role=earner&family_id=f1": { body: { count: 0 } },
  "GET /chat/unopened?role=caregiver&family_id=f1": { body: { count: 0 } },
  "GET /chat/unopened?role=parent&family_id=f1": { body: { count: 0 } },
  "GET /chat/messages?role=earner&family_id=f1": { body: [] },
  "GET /chat/messages?role=caregiver&family_id=f1": { body: [] },
  "GET /chat/messages?role=parent&family_id=f1": { body: [] },
  "GET /parents/p1": { body: SUNITA },
  "GET /parents/p1/dose-events": { body: [] },
  "GET /parents/p1/adherence?days=14": { body: [] },
  "GET /parents/p1/medicines": { body: [] },
  "GET /parents/p1/prescriptions": { body: [] },
  "GET /parents/p1/history": { body: EMPTY_HISTORY },
  "GET /parents/p1/lab-results": { body: [] },
  "GET /parents/p1/lab-reports": { body: [] },
  "GET /parents/p1/stock": { body: [] },
  "GET /parents/p1/remedies": { body: NO_REMEDIES },
  "GET /parents/p1/messages?limit=30": { body: [] },
  "GET /lab-tests": { body: LAB_TESTS },
};

type Options = {
  roles?: Role[]; // of the login, whether it's signed in already or signs in during the test
  signedIn?: boolean;
  telegram?: boolean;
  routes?: Routes;
};

// Returns the requests made, like fakeFetch.
export function openApp(path: string, options: Options = {}): Recorded[] {
  const { roles = [EARNER], signedIn = true, telegram = false, routes = {} } = options;
  setDevPhone(signedIn ? "+919800000001" : null);
  const calls = fakeFetch({ ...EMPTY, "GET /me": { body: me(roles, telegram) }, ...routes });
  render(<App />, { wrapper: withAddress(path) });
  return calls;
}

// For one component that has links in it.
export const renderWithLinks = (ui: ReactNode) => render(ui, { wrapper: withAddress("/") });

const withAddress = (path: string) => ({ children }: { children: ReactNode }) => (
  <MemoryRouter initialEntries={[path]}>
    {children}
    <Address />
  </MemoryRouter>
);

// The address of the open page, for checking where a click or a redirect went.
const Address = () => <output data-testid="address">{useLocation().pathname}</output>;
export const address = () => screen.getByTestId("address").textContent;

// The page's own title. Waits until the page is there.
export const pageTitle = (name: string | RegExp) => screen.findByRole("heading", { level: 1, name });

export const asked = (calls: Recorded[], path: string) => calls.filter((c) => c.path === path).length;

// The JSON sent with the only request of this kind.
export function sentTo(calls: Recorded[], method: string, path: string) {
  const found = calls.filter((c) => c.method === method && c.path === path);
  if (found.length !== 1) throw new Error(`${method} ${path} was sent ${found.length} times`);
  return JSON.parse(String(found[0].init.body));
}

// After each test that opened the app.
export function closeApp() {
  cleanup();
  resetSound();
  FakeAudioContext.last = null;
  setDevPhone(null);
  document.title = "";
  vi.useRealTimers();
  vi.unstubAllGlobals();
}

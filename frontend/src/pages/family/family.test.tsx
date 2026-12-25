import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import {
  address, asked, CAREGIVER, closeApp, EARNER, FAMILY, MISSED_DOSE, openApp, pageTitle, sentTo, SUNITA,
} from "../../test/app";
import type { OpsMetrics } from "../../types";

// The pages in the family's menu: Overview, Alerts, Chat, People and Ops.

afterEach(closeApp);

// --- Overview ---

test("the overview shows each parent, and the earner's way to add one", async () => {
  openApp("/family/f1");
  await pageTitle("Test family");

  expect(await screen.findByText("No doses today")).toBeTruthy();
  fireEvent.click(screen.getByText("Add a parent"));
  await pageTitle("People");
  expect(address()).toBe("/family/f1/people");
});

test("a parent's name on the overview opens their records", async () => {
  openApp("/family/f1", { roles: [CAREGIVER] });
  await pageTitle("Test family");
  expect(screen.queryByText("Add a parent")).toBeNull(); // the earner's to do

  fireEvent.click(within(screen.getByRole("main")).getByRole("link", { name: "Sunita" }));

  await pageTitle("Sunita");
  expect(address()).toBe("/family/f1/parents/p1");
});

test.each([[EARNER, /Add your parent/], [CAREGIVER, "The earner adds them."]])(
  "a family without parents says what comes next, for $role", async (role, text) => {
    openApp("/family/f1", { roles: [role], routes: {
      "GET /families": { body: [{ ...FAMILY, parents: [] }] } } });

    expect(await screen.findByText("No parents yet")).toBeTruthy();
    expect(screen.getByText(text)).toBeTruthy();
  });

test("Telegram shows only when the server says it's on", async () => {
  const routes = { "GET /families/f1/telegram-link": { body: { url: "https://t.me/b", connected: true } } };
  const calls = openApp("/family/f1", { routes });
  await screen.findByText("No doses today");
  expect(document.body.textContent).not.toMatch(/telegram/i);
  expect(asked(calls, "/families/f1/telegram-link")).toBe(0);
  closeApp();

  openApp("/family/f1", { routes, telegram: true });
  expect(await screen.findByText("Telegram connected")).toBeTruthy();
});

// --- Alerts ---

test("an alert moves to Answered once someone has seen it", async () => {
  let alert = MISSED_DOSE;
  openApp("/family/f1/alerts", { roles: [CAREGIVER], routes: {
    "GET /families/f1/alerts?only_open=true": () => ({ body: alert.status === "open" ? [alert] : [] }),
    "GET /families/f1/alerts": () => ({ body: [alert] }),
    "POST /alerts/a1/acknowledge": () => {
      alert = { ...alert, status: "acknowledged", acknowledged_at: "2026-12-17T05:00:00Z" };
      return { body: alert };
    },
  } });
  expect(await screen.findByText("None yet.")).toBeTruthy(); // nothing answered so far

  fireEvent.click(await screen.findByText("I've seen it"));

  expect(await screen.findByText("No open alerts")).toBeTruthy();
  expect(await screen.findByText("Seen · 17 Dec, 10:30")).toBeTruthy();
});

// --- Chat ---

test("the earner can ask in the chat; a caregiver only reads and answers alerts", async () => {
  openApp("/family/f1/chat");
  expect(await screen.findByText("No messages yet.")).toBeTruthy();
  expect(screen.getByRole("textbox")).toBeTruthy();
  closeApp();

  openApp("/family/f1/chat", { roles: [CAREGIVER] });
  expect(await screen.findByText("No messages yet.")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
});

// --- People ---

const RAMESH = { ...SUNITA, id: "p2", name: "Ramesh", phone: "+919800000004", consent_status: "pending" };

function addParent(name: string, phone: string) {
  fireEvent.change(screen.getByLabelText("Parent's name"), { target: { value: name } });
  fireEvent.change(screen.getByLabelText("Parent's phone number"), { target: { value: phone } });
  fireEvent.click(screen.getByRole("button", { name: "Add parent" }));
}

test("the earner adds a parent, who then shows in the list and the menu", async () => {
  let parents = [SUNITA];
  const calls = openApp("/family/f1/people", { routes: {
    "GET /families": () => ({ body: [{ ...FAMILY, parents }] }),
    "POST /families/f1/parents": () => {
      parents = [SUNITA, RAMESH];
      return { status: 201, body: RAMESH };
    },
  } });
  await pageTitle("People");

  addParent("Ramesh", "+919800000004");

  expect(await screen.findAllByRole("link", { name: "Ramesh" })).toHaveLength(2);
  expect(screen.getByText("Waiting for consent")).toBeTruthy();
  expect(sentTo(calls, "POST", "/families/f1/parents")).toEqual({ name: "Ramesh", phone: "+919800000004" });
  // The new parent can be the earner's own number, so the login's roles are loaded again.
  await waitFor(() => expect(asked(calls, "/me")).toBe(2));
});

test("a refused phone number says what it should look like", async () => {
  openApp("/family/f1/people", { routes: { "POST /families/f1/parents": {
    status: 422, body: { detail: [{ msg: "Value error, phone must look like +919800000001" }] } } } });
  await pageTitle("People");

  addParent("Ramesh", "12345");

  expect((await screen.findByRole("alert")).textContent).toBe("phone must look like +919800000001");
  expect((screen.getByLabelText("Parent's name") as HTMLInputElement).value).toBe("Ramesh"); // to correct
});

test("a caregiver sees who is in the family, with nothing to fill in", async () => {
  openApp("/family/f1/people", { roles: [CAREGIVER], routes: { "GET /families/f1/members": { body: [
    { id: "m1", name: "Rahul", phone: "+919800000001", role: "owner", has_login: true, telegram_connected: false },
  ] } } });

  expect(await screen.findByText("Rahul")).toBeTruthy();
  expect(screen.getByText("+919800000002")).toBeTruthy(); // Sunita's
  expect(screen.queryByRole("textbox")).toBeNull();
});

// --- Ops ---

const METRICS: OpsMetrics = {
  llm_calls: 3, llm_by_purpose: { intent_classify: 3 }, llm_by_status: { ok: 2, timeout: 1 },
  latency_ms_avg: 2000, latency_ms_p50: 2000, latency_ms_p95: 2900, input_tokens: 2400,
  output_tokens: 60, cost_usd: 0.0002, cost_today_usd: 0.0123, daily_budget_usd: 0.25, messages_by_status: { sent: 7, failed: 1 },
  inbound_messages: 4, llm_errors: 1, failed_sends: 1,
  all_requests: { route: "all", requests: 1250, errors: 2, slow: 7, avg_ms: 31.4, max_ms: 4200 },
  routes: [
    { route: "POST /chat", requests: 40, errors: 2, slow: 7, avg_ms: 812.5, max_ms: 4200 },
    { route: "GET /me/alarms", requests: 1210, errors: 0, slow: 0, avg_ms: 5.6, max_ms: 90 },
  ],
  worker: { running: true, last_round_at: "2026-12-19T16:50:00Z", took_ms: 48, failed_steps: [] },
};

test("Ops shows the AI's latency, tokens and cost, and the error counts", async () => {
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": { body: METRICS } } });

  expect(await screen.findAllByText("2000 ms")).toHaveLength(2); // average and p50
  expect(screen.getByText("2900 ms")).toBeTruthy();
  expect(screen.getByText("$0.000200")).toBeTruthy();
  expect(screen.getByText("failed AI calls").previousSibling?.textContent).toBe("1");
  expect(screen.getByText("failed messages").previousSibling?.textContent).toBe("1");
  expect(screen.getByText("timeout")).toBeTruthy();
});

test("Ops shows the requests of the last day, and the routes to look at first", async () => {
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": { body: METRICS } } });

  expect((await screen.findByText("requests")).previousSibling?.textContent).toBe("1,250");
  expect(screen.getByText("failed on our side").previousSibling?.textContent).toBe("2");
  expect(screen.getByText("average time").previousSibling?.textContent).toBe("31 ms");
  expect(screen.getByText("took 1 second or longer").previousSibling?.textContent).toBe("7");
  const [first] = within(screen.getByText("POST /chat").closest("tbody")!).getAllByRole("row");
  expect([...first.children].map((cell) => cell.textContent)).toEqual(
    ["POST /chat", "40", "2", "813 ms", "4200 ms"]);
});

test("Ops shows what the AI has cost today, and says when the day's budget is used up", async () => {
  let spent = {};
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": () => ({ body: { ...METRICS, ...spent } }) } });
  expect((await screen.findByText("$0.0123 of $0.25")).nextSibling?.textContent).toBe("spent today");

  closeApp();
  spent = { cost_today_usd: 0.2507 };
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": () => ({ body: { ...METRICS, ...spent } }) } });
  expect((await screen.findByText("$0.2507 of $0.25")).nextSibling?.textContent)
    .toBe("spent today: no more AI until midnight");

  closeApp();
  spent = { daily_budget_usd: null };
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": () => ({ body: { ...METRICS, ...spent } }) } });
  expect(await screen.findByText("$0.0123")).toBeTruthy();
});

test("Ops says whether the reminders are running, and what failed in the last round", async () => {
  let worker = METRICS.worker;
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": () => ({ body: { ...METRICS, worker } }) } });

  expect((await screen.findByText("the worker")).previousSibling?.textContent).toBe("Running");
  expect(screen.getByText("last round").previousSibling?.textContent).toBe("19 Dec, 22:20");
  expect(screen.getByText("steps that failed in it").previousSibling?.textContent).toBe("None");

  closeApp();
  worker = { ...worker, running: false, failed_steps: ["reminders", "sends"] };
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": () => ({ body: { ...METRICS, worker } }) } });

  expect((await screen.findByText("the worker")).previousSibling?.textContent).toBe("Stopped");
  expect(screen.getByText("steps that failed in it").previousSibling?.textContent).toBe("reminders, sends");
});

test("before the first AI call, latencies are dashes, not zeros", async () => {
  openApp("/family/f1/ops", { routes: { "GET /ops/metrics": { body: { ...METRICS, llm_calls: 0,
    latency_ms_avg: null, latency_ms_p50: null, latency_ms_p95: null, llm_by_status: {}, llm_by_purpose: {} } } } });

  expect(await screen.findAllByText("–")).toHaveLength(3);
});

test("a caregiver who opens the address of Ops gets the server's refusal", async () => {
  openApp("/family/f1/ops", { roles: [CAREGIVER], routes: { "GET /ops/metrics": {
    status: 403, body: { detail: "Only a family owner can see this" } } } });

  expect(await screen.findByText("Only a family owner can see this")).toBeTruthy();
});

import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { address, closeApp, EARNER, openApp, pageTitle, PARENT } from "./test/app";

afterEach(closeApp);

const RECORD = "/family/f1/parents/p1";

const PRESCRIPTION = {
  id: "rx1", parent_id: "p1", status: "approved", created_at: "2026-12-16T10:00:00Z", extracted: null,
};
const LAB_REPORT = {
  id: "lr1", parent_id: "p1", kind: "lab_report", file_name: "lab.jpg", mime_type: "image/jpeg",
  status: "approved", created_at: "2026-12-20T10:00:00Z", prompt_version: null, extracted: null,
  approved_at: null,
};
const METRICS = {
  llm_calls: 0, llm_by_purpose: {}, llm_by_status: {}, latency_ms_avg: null, latency_ms_p50: null,
  latency_ms_p95: null, input_tokens: 0, output_tokens: 0, cost_usd: 0,
  cost_today_usd: 0, daily_budget_usd: null, messages_by_status: {},
  inbound_messages: 0, llm_errors: 0, failed_sends: 0,
  all_requests: { route: "all", requests: 0, errors: 0, slow: 0, avg_ms: 0, max_ms: 0 }, routes: [],
  worker: { running: false, last_round_at: null, took_ms: null, failed_steps: [] },
};

// Every address in App.tsx, and what the browser tab is called there.
test.each([
  ["/", "Medicine reminders for ageing parents"],
  ["/features", "Features"],
  ["/how-it-works", "How it works"],
  ["/safety", "Safety"],
  ["/choose", "Continue as"],
  ["/new-family", "Set up your family"],
  ["/family/f1", "Test family"],
  ["/family/f1/alerts", "Alerts"],
  ["/family/f1/chat", "Chat"],
  ["/family/f1/people", "People"],
  ["/family/f1/ops", "Ops"],
  [RECORD, "Sunita today"],
  [`${RECORD}/medicines`, "Medicines: Sunita"],
  [`${RECORD}/medicines/prescriptions/rx1`, "Check the prescription"],
  [`${RECORD}/history`, "History: Sunita"],
  [`${RECORD}/labs`, "Lab results: Sunita"],
  [`${RECORD}/labs/reports/lr1`, "Check the lab report"],
  [`${RECORD}/stock`, "Stock: Sunita"],
  [`${RECORD}/remedies`, "Remedies: Sunita"],
  [`${RECORD}/messages`, "Messages: Sunita"],
  [`${RECORD}/doctor-sheet`, "Doctor visit sheet: Sunita"],
  ["/parent/p1", "घर · Home"],
  ["/parent/p1/health", "मेरी सेहत · My health"],
  ["/no-such-page", "Page not found"],
  ["/family/f1/no-such-page", "Page not found"],
])("%s opens the page %s", async (path, title) => {
  openApp(path, { roles: [EARNER, PARENT], routes: {
    "GET /ops/metrics": { body: METRICS },
    "GET /prescriptions/rx1": { body: PRESCRIPTION },
    "GET /lab-reports/lr1": { body: LAB_REPORT },
  } });

  await waitFor(() => expect(document.title).toBe(`${title} · CareBridge`));
  expect(address()).toBe(path);
  expect(await screen.findAllByRole("heading", { level: 1 })).toHaveLength(1);
});

test("a new page starts at its top", async () => {
  openApp("/family/f1");
  await pageTitle("Test family");
  document.documentElement.scrollTop = 500;

  fireEvent.click(screen.getByRole("link", { name: "People" }));

  await pageTitle("People");
  expect(document.documentElement.scrollTop).toBe(0);
});

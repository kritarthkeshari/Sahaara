import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { resetSound, turnOnSound } from "../alarmSound";
import { missedDose } from "../test/chat";
import { FakeAudioContext } from "../test/fakeAudio";
import { EMPTY_HISTORY } from "../test/history";
import { fakeFetch } from "../test/fakeFetch";
import { LAB_TESTS } from "../test/labTests";
import { NO_REMEDIES } from "../test/remedies";
import type { Family, Parent } from "../types";
import FamilyHome from "./FamilyHome";
import { POLL_MS } from "./SosAlarm";

afterEach(() => {
  cleanup();
  resetSound();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const sunita: Parent = {
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi",
  consent_status: "pending", morning_time: "08:00:00", afternoon_time: "14:00:00",
  night_time: "21:00:00",
};

const family = (role: string): Family => ({ id: "f1", name: "Test family", role, parents: [sunita] });

// What the family page and its parts load.
const FAMILY_PAGE = {
  "GET /families/f1/alerts?only_open=true": { body: [] },
  "GET /chat/unopened?role=earner&family_id=f1": { body: { count: 0 } },
  "GET /chat/unopened?role=caregiver&family_id=f1": { body: { count: 0 } },
  "GET /families/f1/members": { body: [] },
  "GET /parents/p1/dose-events": { body: [] },
};

// What a parent's page loads (Sunita hasn't said yes yet, so there are no doses).
const PARENT_PAGE = {
  "GET /parents/p1/medicines": { body: [] },
  "GET /parents/p1/history": { body: EMPTY_HISTORY },
  "GET /parents/p1/remedies": { body: NO_REMEDIES },
  "GET /parents/p1/prescriptions": { body: [] },
  "GET /parents/p1/messages?limit=30": { body: [] },
  "GET /parents/p1/adherence?days=14": { body: [] },
  "GET /parents/p1/stock": { body: [] },
  "GET /parents/p1/lab-reports": { body: [] },
  "GET /parents/p1/lab-results": { body: [] },
  "GET /lab-tests": { body: LAB_TESTS },
};

const METRICS = {
  llm_calls: 0, llm_by_purpose: {}, llm_by_status: {}, latency_ms_avg: null,
  latency_ms_p50: null, latency_ms_p95: null, input_tokens: 0, output_tokens: 0, cost_usd: 0,
  messages_by_status: {}, inbound_messages: 0, llm_errors: 0, failed_sends: 0,
};

test("a login with no family gets the set-up form, and creating one reloads", async () => {
  const calls = fakeFetch({ "GET /families": { body: [] }, "POST /families": { status: 201, body: {} } });
  const onChanged = vi.fn();
  render(<FamilyHome familyId={null} isOwner onChanged={onChanged} />);

  expect(await screen.findByText("Set up your family")).toBeTruthy();
  expect(screen.queryByText("Ops")).toBeNull(); // no tabs before there is a family

  fireEvent.change(screen.getByLabelText("Family name"), { target: { value: "Test family" } });
  fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Test earner" } });
  fireEvent.click(screen.getByText("Create"));

  // The new family reloads this list and tells the app to reload the roles.
  await vi.waitFor(() => expect(onChanged).toHaveBeenCalledTimes(1));
  expect(calls.filter((c) => c.method === "GET" && c.path === "/families")).toHaveLength(2);
});

test("the earner gets Family, Chat and Ops tabs", async () => {
  const calls = fakeFetch({ "GET /families": { body: [family("owner")] }, ...FAMILY_PAGE,
                            "GET /ops/metrics": { body: METRICS } });
  render(<FamilyHome familyId="f1" isOwner onChanged={() => {}} />);

  expect(await screen.findByText("Test family")).toBeTruthy();
  fireEvent.click(screen.getByText("Ops"));
  expect(await screen.findByText("failed AI calls")).toBeTruthy();
  expect(calls.some((c) => c.path === "/ops/metrics")).toBe(true);

  fireEvent.click(screen.getByText("Family"));
  expect(await screen.findByText("Test family")).toBeTruthy();
});

test("the Chat tab counts the waiting messages, and opening it shows them", async () => {
  fakeFetch({ "GET /families": { body: [family("owner")] }, ...FAMILY_PAGE,
              "GET /chat/unopened?role=earner&family_id=f1": { body: { count: 2 } },
              "GET /chat/messages?role=earner&family_id=f1": { body: [missedDose()] } });
  render(<FamilyHome familyId="f1" isOwner onChanged={() => {}} />);
  expect((await screen.findByLabelText("2 new")).textContent).toBe("2");

  fireEvent.click(screen.getByRole("button", { name: /^Chat/ }));

  expect(await screen.findByText(/Missed dose: Sunita/)).toBeTruthy();
  expect(screen.getByRole("textbox")).toBeTruthy(); // the earner can also ask
  expect(screen.queryByLabelText("2 new")).toBeNull();
});

test("a message that arrives while the chat is closed chimes and shows on the tab", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.stubGlobal("AudioContext", FakeAudioContext);
  turnOnSound();
  let count = 1; // already waiting when the page opened: no chime for it
  fakeFetch({ "GET /families": { body: [family("caregiver")] }, ...FAMILY_PAGE,
              "GET /chat/unopened?role=caregiver&family_id=f1": () => ({ body: { count } }) });
  render(<FamilyHome familyId="f1" isOwner={false} onChanged={() => {}} />);
  await screen.findByLabelText("1 new");
  expect(FakeAudioContext.last!.tones).toEqual([]);

  count = 2;
  await vi.advanceTimersByTimeAsync(POLL_MS);

  expect(await screen.findByLabelText("2 new")).toBeTruthy();
  expect(FakeAudioContext.last!.tones).toEqual([660, 880]);
});

test("a caregiver gets the family page and their chat, without the earner's parts", async () => {
  fakeFetch({ "GET /families": { body: [family("caregiver")] }, ...FAMILY_PAGE,
              "GET /chat/messages?role=caregiver&family_id=f1": { body: [] } });
  render(<FamilyHome familyId="f1" isOwner={false} onChanged={() => {}} />);

  expect(await screen.findByText("Test family")).toBeTruthy();
  expect(screen.queryByText("Ops")).toBeNull();
  expect(screen.queryByText("Add a parent")).toBeNull();

  fireEvent.click(screen.getByText("Chat"));
  expect(await screen.findByText("No messages yet.")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull(); // only the earner and the parent can ask
});

test("opening a parent shows their page, and back returns to the family", async () => {
  fakeFetch({ "GET /families": { body: [family("caregiver")] }, ...FAMILY_PAGE, ...PARENT_PAGE });
  render(<FamilyHome familyId="f1" isOwner={false} onChanged={() => {}} />);

  fireEvent.click(await screen.findByRole("button", { name: "Sunita" }));
  expect(await screen.findByText("Last 14 days")).toBeTruthy();

  fireEvent.click(screen.getByText("← Family"));
  expect(await screen.findByText("Test family")).toBeTruthy();
});

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { answer, asking, fromBot, fromMe } from "../test/chat";
import { fakeFetch } from "../test/fakeFetch";
import type { ChatMessage, DoseEvent, Parent } from "../types";
import ParentHome, { CANCEL_SECONDS } from "./ParentHome";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const parent = (consent: string): Parent => ({
  id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: consent,
  morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
});

const minutesFromNow = (minutes: number) => new Date(Date.now() + minutes * 60_000).toISOString();

const dose = (over: Partial<DoseEvent>): DoseEvent => ({
  id: "d1", medicine_name: "Amlodipine", strength: "5 mg", slot: "morning",
  scheduled_at: minutesFromNow(-10), status: "reminded", reminded_at: null,
  followed_up_at: null, resolved_at: null, confirmed_via: null, ...over,
});

// What the chat on the parent's screen loads.
const CHAT = "GET /chat/messages?role=parent&family_id=f1";
const noMessages = { [CHAT]: { body: [] } };

const posts = (calls: ReturnType<typeof fakeFetch>) =>
  calls.filter((c) => c.method === "POST").map((c) => c.path);

test("before consent it asks the question and loads no doses", async () => {
  const calls = fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("pending") } });

  render(<ParentHome parentId="p1" familyId="f1" />);

  expect(await screen.findByText(/Would you like to receive these reminders/)).toBeTruthy();
  await vi.waitFor(() => expect(calls).toHaveLength(2)); // the parent and the chat, no doses
  expect(calls.map((c) => c.path)).toEqual(["/parents/p1", CHAT.slice(4)]);
  expect(screen.queryByText(/Your messages/)).toBeNull(); // no chat to type in before consent
  expect(screen.getByRole("button", { name: /My medical history/ })).toBeTruthy(); // their own records
});

test("once reminders are on, the parent has a chat to answer and ask in", async () => {
  fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("granted") },
              "GET /parents/p1/dose-events": { body: [] } });

  render(<ParentHome parentId="p1" familyId="f1" />);

  expect(await screen.findByText("आपके संदेश · Your messages")).toBeTruthy();
  expect(screen.getByRole("textbox")).toBeTruthy();
});

test("answering a reminder in the chat updates today's medicines", async () => {
  let taken = false;
  fakeFetch({
    "GET /parents/p1": { body: parent("granted") },
    "GET /parents/p1/dose-events": () => ({
      body: [dose({ status: taken ? "taken" : "reminded" })] }),
    [CHAT]: () => ({ body: taken ? [fromBot({ taken: true }), fromMe()] : [asking()] }),
    "POST /chat/tap": () => {
      taken = true;
      return { body: [fromBot({ taken: true }), fromMe()] };
    },
  });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByRole("button", { name: "ले ली ✅" }));

  // Both the reminder in the chat and the medicine under Today say so.
  await vi.waitFor(() => expect(screen.getAllByText("✅ ले ली · Taken")).toHaveLength(2));
  expect(screen.queryByRole("button", { name: /I took it/ })).toBeNull();
});

test("typing STOP in the chat brings the consent question back, with the chat still there", async () => {
  let messages: ChatMessage[] = [];
  let consent = "granted";
  fakeFetch({
    "GET /parents/p1": () => ({ body: parent(consent) }),
    "GET /parents/p1/dose-events": { body: [] },
    [CHAT]: () => ({ body: messages }),
    "POST /chat": () => {
      consent = "refused";
      messages = [fromMe({ kind: "text", intent: "stop" }),
                  fromBot({ kind: "ack", text: "संदेश बंद कर दिए गए हैं।" })];
      return { body: answer("", { reply: null, kind: "reply", message_id: "me1", messages }) };
    },
  });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.change(await screen.findByRole("textbox"), { target: { value: "STOP" } });
  fireEvent.click(screen.getByRole("button", { name: "भेजें · Send" }));

  expect(await screen.findByText(/Reminders are off right now/)).toBeTruthy();
  expect(screen.getByText("संदेश बंद कर दिए गए हैं।")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull(); // nothing to type until they say yes again
});

test("the consent question says where the data is kept, in Hindi and English", async () => {
  fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("pending") } });

  render(<ParentHome parentId="p1" familyId="f1" />);

  expect(await screen.findByText(/सिंगापुर के एक सर्वर पर रखी जाती है/)).toBeTruthy();
  expect(screen.getByText(/Your information is kept on a server in Singapore/)).toBeTruthy();
});

test("saying yes turns the reminders on", async () => {
  let consent = "pending";
  const calls = fakeFetch({ ...noMessages,
    "GET /parents/p1": () => ({ body: parent(consent) }),
    "POST /parents/p1/consent": () => {
      consent = "granted";
      return { body: parent("granted") };
    },
    "GET /parents/p1/dose-events": { body: [] },
  });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByRole("button", { name: "हाँ · Yes" }));

  expect(await screen.findByText(/No medicines today/)).toBeTruthy();
  expect(JSON.parse(calls.find((c) => c.method === "POST")!.init.body as string))
    .toEqual({ granted: true });
});

test("one tap marks every due medicine of that time of day as taken", async () => {
  let doses = [
    dose({ id: "a" }),
    dose({ id: "b", medicine_name: "Metformin", strength: "500 mg" }),
    dose({ id: "c", slot: "night", scheduled_at: minutesFromNow(300), status: "scheduled" }),
  ];
  const take = (id: string) => () => {
    doses = doses.map((d) => (d.id === id ? { ...d, status: "taken" as const } : d));
    return { body: {} };
  };
  const calls = fakeFetch({ ...noMessages,
    "GET /parents/p1": { body: parent("granted") },
    "GET /parents/p1/dose-events": () => ({ body: doses }),
    "POST /dose-events/a/confirm": take("a"),
    "POST /dose-events/b/confirm": take("b"),
  });
  render(<ParentHome parentId="p1" familyId="f1" />);

  // Only the morning has a button: the night dose is 5 hours away.
  fireEvent.click(await screen.findByRole("button", { name: /I took it/ }));

  expect(await screen.findByText("✅ ले ली · Taken")).toBeTruthy();
  expect(posts(calls)).toEqual(["/dose-events/a/confirm", "/dose-events/b/confirm"]);
  expect(screen.getByText(/Later, at/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: /I took it/ })).toBeNull();
});

test("stopping the reminders asks once more first", async () => {
  const calls = fakeFetch({ ...noMessages,
    "GET /parents/p1": { body: parent("granted") },
    "GET /parents/p1/dose-events": { body: [] },
    "POST /parents/p1/consent": { body: parent("refused") },
  });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByText("रिमाइंडर बंद करें · Stop reminders"));
  expect(posts(calls)).toEqual([]);
  fireEvent.click(screen.getByText("हाँ, बंद करें · Yes, stop"));

  await vi.waitFor(() => expect(posts(calls)).toEqual(["/parents/p1/consent"]));
  expect(JSON.parse(calls.find((c) => c.method === "POST")!.init.body as string))
    .toEqual({ granted: false });
});

// The help button waits CANCEL_SECONDS before alerting. Fake timers jump
// through the countdown one second at a time.
async function tick(seconds: number) {
  for (let i = 0; i < seconds; i++) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
  }
}

test("a mistaken press of the help button can be cancelled", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const calls = fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("pending") },
                            "POST /parents/p1/sos": { status: 201, body: {} } });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByRole("button", { name: /I need help/ }));
  expect(screen.getByText(new RegExp(`help in ${CANCEL_SECONDS}…`))).toBeTruthy();
  fireEvent.click(screen.getByText("रद्द करें · Cancel"));
  await tick(CANCEL_SECONDS + 1);

  expect(posts(calls)).toEqual([]);
  expect(screen.getByRole("button", { name: /I need help/ })).toBeTruthy();
});

test("if not cancelled, the help request goes to the family after the countdown", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const calls = fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("pending") },
                            "POST /parents/p1/sos": { status: 201, body: {} } });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByRole("button", { name: /I need help/ }));
  await tick(CANCEL_SECONDS - 1);
  expect(posts(calls)).toEqual([]); // still counting
  await tick(1);

  expect(await screen.findByText(/Your family has been told/)).toBeTruthy();
  expect(posts(calls)).toEqual(["/parents/p1/sos"]);
});

test("if the help request fails, it says to call instead", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  fakeFetch({ ...noMessages, "GET /parents/p1": { body: parent("pending") },
              "POST /parents/p1/sos": { status: 500, body: { detail: "Server error" } } });
  render(<ParentHome parentId="p1" familyId="f1" />);

  fireEvent.click(await screen.findByRole("button", { name: /I need help/ }));
  await tick(CANCEL_SECONDS);

  expect(await screen.findByText(/Please call your family or 112/)).toBeTruthy();
});

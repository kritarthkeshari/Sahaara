import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { resetSound } from "../alarmSound";
import { FakeAudioContext } from "../test/fakeAudio";
import { fakeFetch, NO_NETWORK } from "../test/fakeFetch";
import type { Alarm } from "../types";
import { ALERTS_CHANGED } from "../alerts";
import SosAlarm from "./SosAlarm";

afterEach(() => {
  cleanup();
  resetSound();
  FakeAudioContext.last = null;
  vi.unstubAllGlobals();
});

const alarm: Alarm = {
  id: "s1", family_id: "f1", parent_id: "p1", parent_name: "Sunita",
  text: "seene mein dard hai", source: "telegram", created_at: "2026-12-20T04:00:00Z",
  again: [], notify_count: 2,
  contacts: [
    { name: "Sunita", role: "parent", phone: "+919800000002" },
    { name: "Asha", role: "caregiver", phone: "+919800000003" },
  ],
  deliveries: [
    { member_name: "Rahul", status: "opened", error: null },
    { member_name: "Asha", status: "waiting", error: null },
    { member_name: "Meena", status: "failed", error: "bot was blocked" },
  ],
};

const postBody = (calls: ReturnType<typeof fakeFetch>) =>
  JSON.parse(calls.find((c) => c.method === "POST")!.init.body as string);

test("shows nothing while no SOS is open", async () => {
  const calls = fakeFetch({ "GET /me/alarms": { body: [] } });

  const { container } = render(<SosAlarm />);

  await waitFor(() => expect(calls).toHaveLength(1));
  expect(container.textContent).toBe("");
});

test("an open SOS covers the screen with call buttons and who was told", async () => {
  fakeFetch({ "GET /me/alarms": { body: [alarm] } });

  render(<SosAlarm />);

  const dialog = await screen.findByRole("alertdialog");
  expect(dialog.textContent).toMatch(/SOS: Sunita needs help/);
  expect(screen.getByText("seene mein dard hai")).toBeTruthy();
  expect(screen.getByText(/· alert repeated 2 times/)).toBeTruthy();
  expect(screen.getByRole("link", { name: /Asha/ }).getAttribute("href")).toBe("tel:+919800000003");
  expect(screen.getByText("Rahul's app has shown it")).toBeTruthy();
  expect(screen.getByText("Asha hasn't opened the app yet, please call")).toBeTruthy();
  expect(screen.getByText("Not delivered to Meena (bot was blocked)")).toBeTruthy();
  expect(dialog.textContent).not.toMatch(/telegram/i);
});

test("the help button in the app is described as such", async () => {
  fakeFetch({ "GET /me/alarms": { body: [{ ...alarm, source: "web_button", notify_count: 0 }] } });

  render(<SosAlarm />);

  expect(await screen.findByText("Pressed the help button in the app.")).toBeTruthy();
  expect(screen.queryByText(/repeated/)).toBeNull();
});

test("an SOS from the chat says so and quotes the parent", async () => {
  fakeFetch({ "GET /me/alarms": { body: [{ ...alarm, source: "web_chat", text: "saans nahi aa rahi" }] } });

  render(<SosAlarm />);

  const what = await screen.findByText(/Said in the chat/);
  expect(what.textContent).toBe("Said in the chat: saans nahi aa rahi");
});

test("asking again shows in the same alarm: the last few times, with their words", async () => {
  const call = (minute: number, text: string) =>
    ({ at: `2026-12-20T04:0${minute}:00Z`, source: "web_chat" as const, text });
  fakeFetch({ "GET /me/alarms": { body: [{ ...alarm, source: "web_button", again: [
    call(1, "first words"), call(2, "gir gayi"), call(3, "saans nahi aa rahi"),
    { ...call(4, "Pressed the help button in the app"), source: "web_button" },
  ] }] } });

  render(<SosAlarm />);

  const dialog = await screen.findByRole("alertdialog");
  expect(screen.getAllByRole("alertdialog")).toHaveLength(1);
  expect(screen.getAllByText(/^Asked again at/)).toHaveLength(3);
  expect(dialog.textContent).toMatch(/Said in the chat: saans nahi aa rahi/);
  expect(dialog.textContent).not.toMatch(/first words/); // the call buttons stay in view
});

test("'I'm on it' acknowledges the SOS and closes the alarm", async () => {
  let open = [alarm];
  const calls = fakeFetch({
    "GET /me/alarms": () => ({ body: open }),
    "POST /alerts/s1/acknowledge": () => {
      open = [];
      return { body: {} };
    },
  });
  render(<SosAlarm />);

  fireEvent.click(await screen.findByText("I'm on it"));

  await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  expect(postBody(calls)).toEqual({ resolution: "on_it" });
});

test("acknowledging tells the alerts list to reload", async () => {
  const reloads = vi.fn();
  window.addEventListener(ALERTS_CHANGED, reloads);
  fakeFetch({ "GET /me/alarms": { body: [alarm] }, "POST /alerts/s1/acknowledge": { body: {} } });
  render(<SosAlarm />);

  fireEvent.click(await screen.findByText("I'm on it"));

  await waitFor(() => expect(reloads).toHaveBeenCalledTimes(1));
  window.removeEventListener(ALERTS_CHANGED, reloads);
});

test("'False alarm' is recorded as a false alarm", async () => {
  const calls = fakeFetch({
    "GET /me/alarms": { body: [alarm] },
    "POST /alerts/s1/acknowledge": { body: {} },
  });
  render(<SosAlarm />);

  fireEvent.click(await screen.findByText("False alarm"));

  await waitFor(() => expect(calls.some((c) => c.method === "POST")).toBe(true));
  expect(postBody(calls)).toEqual({ resolution: "false_alarm" });
});

test("if acknowledging fails, the alarm stays up and says why", async () => {
  fakeFetch({
    "GET /me/alarms": { body: [alarm] },
    "POST /alerts/s1/acknowledge": { status: 404, body: { detail: "Alert not found" } },
  });
  render(<SosAlarm />);

  fireEvent.click(await screen.findByText("I'm on it"));

  expect(await screen.findByText("Alert not found")).toBeTruthy();
  expect(screen.getByRole("alertdialog")).toBeTruthy();
});

test("more than one SOS: the others are counted, and come up after the first", async () => {
  let open = [alarm, { ...alarm, id: "s2", parent_name: "Ramesh" }];
  fakeFetch({
    "GET /me/alarms": () => ({ body: open }),
    "POST /alerts/s1/acknowledge": () => {
      open = open.slice(1);
      return { body: {} };
    },
  });
  render(<SosAlarm />);

  expect((await screen.findByRole("alertdialog")).textContent).toMatch(/1 more SOS waiting after this one/);
  fireEvent.click(screen.getByText("I'm on it"));

  expect(await screen.findByText("SOS: Ramesh needs help")).toBeTruthy();
});

test("keeps checking for new SOS alerts", async () => {
  const calls = fakeFetch({ "GET /me/alarms": { body: [] } });

  render(<SosAlarm pollMs={20} />);

  await waitFor(() => expect(calls.length).toBeGreaterThanOrEqual(3));
});

test("says so when the connection is lost, because then no SOS can ring here", async () => {
  let online = false;
  fakeFetch({ "GET /me/alarms": () => (online ? { body: [] } : NO_NETWORK()) });
  render(<SosAlarm pollMs={20} />);

  expect((await screen.findByRole("alert")).textContent).toBe("No connection: an SOS can't ring here");

  online = true;
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
});

test("one missed check is no reason to worry anyone", async () => {
  let checks = 0;
  const calls = fakeFetch({ "GET /me/alarms": () => {
    checks += 1;
    return checks === 2 ? NO_NETWORK() : { body: [] };
  } });
  render(<SosAlarm pollMs={20} />);

  await waitFor(() => expect(calls.length).toBeGreaterThan(4));
  expect(screen.queryByRole("alert")).toBeNull();
});

test("the sound button turns the beeping on, and it keeps beeping while the SOS is open",
  async () => {
    vi.stubGlobal("AudioContext", FakeAudioContext);
    fakeFetch({ "GET /me/alarms": { body: [alarm] } });
    render(<SosAlarm />);
    await screen.findByRole("alertdialog");
    expect(screen.getByText(/Tap anywhere to hear the alarm/)).toBeTruthy();

    fireEvent.click(screen.getByText("Turn on alarm sound"));

    // a test beep, then the alarm's own beeping: two tones each
    await waitFor(() => expect(FakeAudioContext.last!.tones.length).toBeGreaterThanOrEqual(4));
    expect(screen.queryByText("Turn on alarm sound")).toBeNull();
    expect(screen.queryByText(/Tap anywhere/)).toBeNull();
  });

test("any click on the page turns the sound on", async () => {
  vi.stubGlobal("AudioContext", FakeAudioContext);
  fakeFetch({ "GET /me/alarms": { body: [alarm] } });
  render(<SosAlarm />);

  fireEvent.pointerDown(await screen.findByRole("alertdialog"));

  await waitFor(() => expect(FakeAudioContext.last!.tones.length).toBeGreaterThanOrEqual(2));
});

test("a desktop notification shows once each time they ask, when the person allowed them", async () => {
  const shown: string[] = [];
  let again: Alarm["again"] = [];
  class FakeNotification {
    static permission = "granted";
    constructor(title: string, options: NotificationOptions) {
      shown.push(`${title}: ${options.body}`);
    }
  }
  vi.stubGlobal("Notification", FakeNotification);
  const calls = fakeFetch({ "GET /me/alarms": () => ({ body: [{ ...alarm, again }] }) });

  render(<SosAlarm pollMs={20} />);

  await waitFor(() => expect(calls.length).toBeGreaterThanOrEqual(3)); // checked again and again
  expect(shown).toEqual(["SOS: Sunita needs help: seene mein dard hai"]);

  again = [{ at: "2026-12-20T04:05:00Z", source: "web_chat", text: "jaldi aao" }];
  await waitFor(() => expect(shown).toHaveLength(2));
  expect(shown[1]).toBe("SOS: Sunita needs help: jaldi aao");
});

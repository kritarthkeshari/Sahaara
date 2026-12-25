import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { turnOnSound } from "../alarmSound";
import { POLL_MS } from "../alerts";
import { address, asked, closeApp, EARNER, openApp, pageTitle, PARENT, SOS } from "../test/app";
import { FakeAudioContext } from "../test/fakeAudio";

afterEach(closeApp);

const HELP = { name: "मदद चाहिए · I need help" };
const menu = () => within(screen.getByRole("navigation", { name: "मेनू · Menu" }));

test("greets the parent, with the help button on both of their pages", async () => {
  const calls = openApp("/parent/p1", { roles: [PARENT] });
  await pageTitle("नमस्ते, Sunita");
  expect(screen.getByRole("button", HELP)).toBeTruthy();

  fireEvent.click(menu().getByRole("link", { name: "मेरी सेहत · My health" }));

  expect(await screen.findByRole("heading", { name: "मेरी सेहत की जानकारी · My medical history" })).toBeTruthy();
  expect(address()).toBe("/parent/p1/health");
  expect(screen.getByRole("button", HELP)).toBeTruthy();
  // The family's list, its alarm and its alerts aren't for a parent's login.
  expect(calls.filter((c) => /families|alarms|alerts/.test(c.path))).toEqual([]);
});

test("the help button stays even when the page under it can't be drawn", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {}); // React reports the error there
  openApp("/parent/p1", { roles: [PARENT], routes: {
    "GET /parents/p1/dose-events": { body: [null] } } }); // nonsense

  expect(await screen.findByText(/This page couldn't be shown/)).toBeTruthy();
  expect(screen.getByRole("button", { name: "फिर से खोलें · Load it again" })).toBeTruthy();
  expect(screen.getByRole("button", HELP)).toBeTruthy();
});

test("another parent's address says it isn't theirs", async () => {
  const calls = openApp("/parent/p2", { roles: [PARENT] });

  expect(await screen.findByText("This page isn't one of yours")).toBeTruthy();
  expect(calls.map((c) => c.path)).toEqual(["/me"]);
});

test("a reminder that arrives on the health page chimes and shows on Home", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.stubGlobal("AudioContext", FakeAudioContext);
  turnOnSound();
  let count = 0;
  const calls = openApp("/parent/p1/health", { roles: [PARENT], routes: {
    "GET /chat/unopened?role=parent&family_id=f1": () => ({ body: { count } }) } });
  await waitFor(() => expect(asked(calls, "/chat/unopened?role=parent&family_id=f1")).toBe(1));

  count = 1;
  await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS); });

  expect(await menu().findByLabelText("1 new")).toBeTruthy();
  expect(FakeAudioContext.last!.tones).toEqual([660, 880]);
});

test("someone who also looks after another parent hears that alarm here too", async () => {
  const calls = openApp("/parent/p1", {
    roles: [PARENT, { ...EARNER, family_id: "f2" }],
    routes: { "GET /me/alarms": { body: [{ ...SOS, parent_name: "Ramesh" }] } },
  });

  expect((await screen.findByRole("alertdialog")).textContent).toContain("SOS: Ramesh needs help");
  expect(asked(calls, "/me/alarms")).toBeGreaterThan(0);
});

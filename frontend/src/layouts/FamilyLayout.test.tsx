import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { turnOnSound } from "../alarmSound";
import { POLL_MS } from "../alerts";
import { address, asked, CAREGIVER, closeApp, EARNER, MISSED_DOSE, openApp, pageTitle, PARENT, SOS } from "../test/app";
import { missedDose } from "../test/chat";
import { FakeAudioContext } from "../test/fakeAudio";
import { greeting } from "./FamilyLayout";

afterEach(closeApp);

const menu = (name: string) => within(screen.getByRole("navigation", { name }));

test("greets by the time of day", () => {
  expect([0, 11, 12, 16, 17, 23].map(greeting)).toEqual(["Good morning", "Good morning",
    "Good afternoon", "Good afternoon", "Good evening", "Good evening"]);
});

test.each([
  ["the earner", EARNER, ["Overview", "Alerts", "Chat", "People", "Ops"], "Earner (family owner)"],
  ["a caregiver", CAREGIVER, ["Overview", "Alerts", "Chat", "People"], "Caregiver"],
])("the menu of %s: the pages, the parents, and who is signed in", async (_who, role, pages, roleText) => {
  openApp("/family/f1/people", { roles: [role] });
  await pageTitle("People");

  expect(menu("Family").getAllByRole("link").map((a) => a.textContent)).toEqual(pages);
  expect(menu("Family").getByText("People").closest("a")!.getAttribute("aria-current")).toBe("page");
  expect(menu("Parents").getByRole("link", { name: "Sunita" }).getAttribute("href")).toBe("/family/f1/parents/p1");
  expect(screen.getByText(roleText)).toBeTruthy();
  expect(screen.queryByText("Switch role")).toBeNull(); // there's only one
});

test("if the reminders stop, every page says so", async () => {
  openApp("/family/f1/people", { roles: [CAREGIVER], routes: { "GET /health/worker": {
    status: 503, body: { status: "late", last_round_at: "2026-12-17T04:00:00Z" } } } });

  expect(await screen.findByText("Reminders have stopped")).toBeTruthy();
  await pageTitle("People"); // the page itself still works
});

test("a page that can't be drawn doesn't take the menu and the alarm with it", async () => {
  vi.spyOn(console, "error").mockImplementation(() => {}); // React reports the error there
  const calls = openApp("/family/f1/alerts", {
    routes: { "GET /families/f1/alerts?only_open=true": { body: [null] } } }); // nonsense

  expect(await screen.findByText("This page couldn't be shown")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Load it again" })).toBeTruthy();
  expect(asked(calls, "/me/alarms")).toBeGreaterThan(0);

  fireEvent.click(menu("Family").getByText("People")); // another page is fine

  await pageTitle("People");
  expect(screen.queryByText("This page couldn't be shown")).toBeNull();
});

test("Chat counts the waiting messages, and opening it shows them", async () => {
  openApp("/family/f1", { routes: {
    "GET /chat/unopened?role=earner&family_id=f1": { body: { count: 2 } },
    "GET /chat/messages?role=earner&family_id=f1": { body: [missedDose()] },
  } });
  expect((await screen.findByLabelText("2 new")).textContent).toBe("2");

  fireEvent.click(menu("Family").getByText("Chat"));

  expect(await screen.findByText(/Missed dose: Sunita/)).toBeTruthy();
  expect(screen.queryByLabelText("2 new")).toBeNull();
});

test("a message that arrives while another page is open chimes and is counted", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  vi.stubGlobal("AudioContext", FakeAudioContext);
  turnOnSound();
  let count = 1; // already waiting when the page opened: no chime for it
  openApp("/family/f1", { roles: [CAREGIVER], routes: {
    "GET /chat/unopened?role=caregiver&family_id=f1": () => ({ body: { count } }) } });
  await screen.findByLabelText("1 new");
  expect(FakeAudioContext.last!.tones).toEqual([]);

  count = 2;
  await act(async () => { await vi.advanceTimersByTimeAsync(POLL_MS); });

  expect(await screen.findByLabelText("2 new")).toBeTruthy();
  expect(FakeAudioContext.last!.tones).toEqual([660, 880]);
});

test("Alerts counts the open ones, and answering one updates it at once", async () => {
  let open = [MISSED_DOSE];
  openApp("/family/f1", { routes: {
    "GET /families/f1/alerts?only_open=true": () => ({ body: open }),
    "POST /alerts/a1/acknowledge": () => {
      open = [];
      return { body: {} };
    },
  } });
  expect(await screen.findByLabelText("1 open")).toBeTruthy();

  fireEvent.click(await screen.findByText("I've seen it"));

  await waitFor(() => expect(screen.queryByLabelText("1 open")).toBeNull());
});

test("an SOS rings over whichever page is open", async () => {
  openApp("/family/f1/people", { roles: [CAREGIVER], routes: { "GET /me/alarms": { body: [SOS] } } });

  expect((await screen.findByRole("alertdialog")).textContent).toContain("SOS: Sunita needs help");
});

test("another family's address says it isn't theirs, and asks the API for nothing", async () => {
  const calls = openApp("/family/f2/people");

  expect(await screen.findByText("This page isn't one of yours")).toBeTruthy();
  expect(calls.map((c) => c.path)).toEqual(["/me"]);
  fireEvent.click(screen.getByText("Go to my page"));
  await pageTitle("Test family");
  expect(address()).toBe("/family/f1");
});

test("a parent's own login doesn't open the family's pages", async () => {
  const calls = openApp("/family/f1", { roles: [PARENT] });

  expect(await screen.findByText("This page isn't one of yours")).toBeTruthy();
  expect(asked(calls, "/families")).toBe(0);
});

test("if the family can't be loaded it says so, and the menu and the alarm stay", async () => {
  const calls = openApp("/family/f1", { routes: {
    "GET /families": { status: 500, body: { detail: "Server error" } } } });

  expect((await screen.findByRole("alert")).textContent).toBe("Server error");
  expect(menu("Family").getByText("Chat")).toBeTruthy();
  expect(asked(calls, "/me/alarms")).toBeGreaterThan(0);
});

import { screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { CAREGIVER, closeApp, EARNER, FAMILY, openApp, pageTitle, SUNITA } from "../test/app";

afterEach(closeApp);

test("shows whose records these are, with a tab for each kind", async () => {
  openApp("/family/f1/parents/p1/stock");
  await pageTitle("Sunita");

  const tabs = within(screen.getByRole("navigation", { name: "Sunita's records" })).getAllByRole("link");
  expect(tabs.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
    ["Today", "/family/f1/parents/p1"],
    ["Medicines", "/family/f1/parents/p1/medicines"],
    ["History", "/family/f1/parents/p1/history"],
    ["Lab results", "/family/f1/parents/p1/labs"],
    ["Stock", "/family/f1/parents/p1/stock"],
    ["Remedies", "/family/f1/parents/p1/remedies"],
    ["Messages", "/family/f1/parents/p1/messages"],
  ]);
  expect(tabs.filter((a) => a.getAttribute("aria-current")).map((a) => a.textContent)).toEqual(["Stock"]);
  expect(screen.getByText("Reminders on")).toBeTruthy();
  expect(screen.getByRole("link", { name: "Doctor visit sheet" })).toBeTruthy();
});

test("says so when the parent hasn't agreed to reminders yet", async () => {
  openApp("/family/f1/parents/p1", { routes: {
    "GET /families": { body: [{ ...FAMILY, parents: [{ ...SUNITA, consent_status: "pending" }] }] } } });

  expect(await screen.findByText("Waiting for consent")).toBeTruthy();
});

test("a parent who isn't in this family is refused, and nothing about them is asked for", async () => {
  const calls = openApp("/family/f1/parents/p9/history");

  expect(await screen.findByText("This page isn't one of yours")).toBeTruthy();
  expect(calls.some((c) => c.path.startsWith("/parents/"))).toBe(false);
});

test.each([[false, EARNER, 0], [true, EARNER, 1], [true, CAREGIVER, 0]])(
  "the parent's Start link: Telegram on %s, asked for by $role.role, %i times", async (telegram, role, times) => {
    const link = { url: "https://t.me/b?start=p_x", connected: false };
    const calls = openApp("/family/f1/parents/p1/medicines", {
      roles: [role], telegram, routes: { "GET /parents/p1/telegram-link": { body: link } } });
    await screen.findByText("No medicines yet.");

    expect(calls.filter((c) => c.path.endsWith("/telegram-link"))).toHaveLength(times);
  });

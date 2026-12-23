import { screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { asked, closeApp, openApp, PARENT } from "../../test/app";
import { HISTORY } from "../../test/history";

// The parent's own two pages.

afterEach(closeApp);

const routes = { "GET /parents/p1/history": { body: HISTORY } };

test("Home has today's medicines and the chat, and no health details", async () => {
  const calls = openApp("/parent/p1", { roles: [PARENT], routes });

  expect(await screen.findByRole("heading", { name: "आज की दवाई · Today's medicines" })).toBeTruthy();
  expect(await screen.findByRole("heading", { name: "आपके संदेश · Your messages" })).toBeTruthy();
  expect(asked(calls, "/parents/p1/history")).toBe(0); // those load only when the parent opens them
});

test("My health has the history, to show at a clinic", async () => {
  openApp("/parent/p1/health", { roles: [PARENT], routes });

  expect(await screen.findByText("Penicillin")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "आज की दवाई · Today's medicines" })).toBeNull();
});

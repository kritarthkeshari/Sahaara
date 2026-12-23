import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { address, closeApp, EARNER, me, openApp, pageTitle } from "../test/app";

afterEach(closeApp);

const signIn = () => fireEvent.click(screen.getByRole("button", { name: /Demo earner/ }));

test("signed out, a page asks for a login first, and opens after it", async () => {
  const calls = openApp("/family/f1/alerts", { signedIn: false });

  expect(address()).toBe("/signin");
  expect(calls.map((c) => c.path)).toEqual(["/health"]); // nothing about the family was asked for
  signIn();

  await pageTitle("Alerts");
  expect(address()).toBe("/family/f1/alerts");
});

test.each(["/family/f2/alerts", "/family/f11", "/parent/p1"])(
  "after signing in, %s isn't opened: it isn't one of this login's", async (path) => {
    openApp(path, { signedIn: false });
    signIn();

    await pageTitle("Test family");
    expect(address()).toBe("/family/f1");
  });

test("after signing out on purpose, the next login starts at its own first page", async () => {
  openApp("/family/f1/alerts");
  await pageTitle("Alerts");

  fireEvent.click(screen.getByText("Sign out"));
  expect(address()).toBe("/signin");
  signIn();

  await pageTitle("Test family");
  expect(address()).toBe("/family/f1");
});

test("if the login can't be loaded it says why, and can be tried again", async () => {
  let up = false;
  openApp("/family/f1", { routes: { "GET /me": () => (up ? { body: me([EARNER]) }
    : { status: 503, body: { detail: "Try again in a minute" } }) } });
  expect((await screen.findByRole("alert")).textContent).toBe("Try again in a minute");

  up = true;
  fireEvent.click(screen.getByText("Try again"));

  expect(await pageTitle("Test family")).toBeTruthy();
});

test("a wrong number can be changed", async () => {
  openApp("/family/f1", { routes: { "GET /me": { status: 401, body: { detail: "Sign in first" } } } });

  fireEvent.click(await screen.findByText("Use another number"));

  await waitFor(() => expect(address()).toBe("/signin"));
  expect((screen.getByLabelText("Your phone") as HTMLInputElement).value).toBe("");
});

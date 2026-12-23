import { fireEvent, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { address, closeApp, openApp, pageTitle, SOS } from "../test/app";

afterEach(closeApp);

const menu = () => within(screen.getByRole("navigation", { name: "CareBridge" }));

test("the menu leads to every public page, and to the sign-in", async () => {
  openApp("/", { signedIn: false });

  expect(menu().getAllByRole("link").map((a) => a.getAttribute("href")))
    .toEqual(["/features", "/how-it-works", "/safety", "/signin"]);
  fireEvent.click(menu().getByText("Safety"));

  expect(await pageTitle("Careful by design")).toBeTruthy();
  expect(address()).toBe("/safety");
});

test("on a phone the menu opens with a button, and closes on the new page", async () => {
  openApp("/", { signedIn: false });

  fireEvent.click(screen.getByRole("button", { name: "Open the menu" }));
  expect(screen.getByRole("button", { name: "Close the menu" }).getAttribute("aria-expanded")).toBe("true");
  fireEvent.click(menu().getByText("Features"));

  expect((await screen.findByRole("button", { name: "Open the menu" })).getAttribute("aria-expanded")).toBe("false");
});

test("someone signed in gets the way back into the app instead", async () => {
  openApp("/features");

  fireEvent.click(menu().getByText("Open the app"));

  await pageTitle("Test family");
  expect(address()).toBe("/family/f1");
});

test("an SOS rings here too, for someone signed in who looks after a parent", async () => {
  openApp("/", { routes: { "GET /me/alarms": { body: [SOS] } } });

  expect((await screen.findByRole("alertdialog")).textContent).toContain("SOS: Sunita needs help");
});

test("the footer says whether the app is up, and that the demo is made up", async () => {
  openApp("/", { signedIn: false });

  expect(await screen.findByText("API: ok · Database: up")).toBeTruthy();
  expect(screen.getByText("The demo family, its messages and its medicines are made up.")).toBeTruthy();
});

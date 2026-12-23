import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { address, CAREGIVER, closeApp, EARNER, me, openApp, pageTitle, PARENT, sentTo } from "../test/app";
import type { Recorded } from "../test/fakeFetch";
import type { Role } from "../types";

// Getting in: signing in, the first page of each login, choosing a role, a new family.

afterEach(closeApp);

const loginSent = (calls: Recorded[]) =>
  (calls.find((c) => c.path === "/me")!.init.headers as Record<string, string>)["X-Dev-User"];

test("a typed number signs in, and a login with no family is asked to create one", async () => {
  const calls = openApp("/signin", { signedIn: false, roles: [] });

  fireEvent.change(screen.getByLabelText("Your phone"), { target: { value: " +919800000005 " } });
  fireEvent.click(screen.getByText("Continue"));

  await pageTitle("Set up your family");
  expect(address()).toBe("/new-family");
  expect(loginSent(calls)).toBe("+919800000005"); // without the spaces
});

test.each([
  [/Demo earner/, EARNER, "+919800000001", "/family/f1"],
  [/Demo caregiver/, CAREGIVER, "+919800000003", "/family/f1"],
  [/Demo parent/, PARENT, "+919800000002", "/parent/p1"],
])("the button %s signs in with its number and opens its first page", async (button, role, phone, home) => {
  const calls = openApp("/signin", { signedIn: false, roles: [role] });

  fireEvent.click(screen.getByRole("button", { name: button }));

  await waitFor(() => expect(address()).toBe(home));
  expect(loginSent(calls)).toBe(phone);
});

test("someone already signed in goes straight on", async () => {
  openApp("/signin");

  await pageTitle("Test family");
  expect(address()).toBe("/family/f1");
});

test("several roles show a choice, and Switch role comes back to it", async () => {
  openApp("/start", { roles: [EARNER, PARENT] });

  await pageTitle("Continue as");
  fireEvent.click(screen.getByRole("link", { name: /^Parent/ }));
  await pageTitle("नमस्ते, Sunita");
  fireEvent.click(screen.getByText("Switch role"));

  await pageTitle("Continue as");
  expect(address()).toBe("/choose");
});

test("signing out from the choice ends the session", async () => {
  openApp("/choose", { roles: [EARNER, PARENT] });

  fireEvent.click(await screen.findByText("Sign out"));

  await pageTitle("Welcome back");
  expect(address()).toBe("/signin");
});

async function createFamily() {
  fireEvent.change(await screen.findByLabelText("Family name"), { target: { value: "Test family" } });
  fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Test earner" } });
  fireEvent.click(screen.getByText("Create"));
}

test("creating a family makes the login its earner and opens it", async () => {
  let roles: Role[] = [];
  const calls = openApp("/new-family", { routes: {
    "GET /me": () => ({ body: me(roles) }),
    "POST /families": () => {
      roles = [EARNER];
      return { status: 201, body: {} };
    },
  } });

  await createFamily();

  await pageTitle("Test family");
  expect(address()).toBe("/family/f1");
  expect(sentTo(calls, "POST", "/families")).toEqual({ name: "Test family", owner_name: "Test earner" });
});

test("a refused family says why and can be sent again", async () => {
  openApp("/new-family", { roles: [], routes: {
    "POST /families": { status: 422, body: { detail: [{ msg: "Value error, name is too long" }] } } } });

  await createFamily();

  expect((await screen.findByRole("alert")).textContent).toBe("name is too long");
  expect((screen.getByText("Create") as HTMLButtonElement).disabled).toBe(false);
});

test("an address that isn't a page says so and leads back", async () => {
  openApp("/familly", { signedIn: false });

  await pageTitle("There's no page here");
  fireEvent.click(screen.getByText("Go to the start page"));
  expect(address()).toBe("/");
});

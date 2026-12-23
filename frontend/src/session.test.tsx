import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { getDevPhone, setDevPhone } from "./api";
import { DEMO_LOGINS, homeOf, SessionProvider, useSession } from "./session";
import { CAREGIVER, EARNER, PARENT } from "./test/app";

afterEach(() => {
  cleanup();
  setDevPhone(null);
  vi.unstubAllGlobals();
});

const A = "+919800000001";
const B = "+919800000003";

// Shows what the session holds, and signs in as A or B.
function Probe() {
  const { phone, me, error, signIn, signOut } = useSession();
  return (
    <>
      <p role="status">{`${phone ?? "signed out"}, ${me?.user_id ?? "not loaded"}, ${error ?? "no error"}`}</p>
      <button onClick={() => signIn(A)}>A</button>
      <button onClick={() => signIn(B)}>B</button>
      <button onClick={signOut}>Sign out</button>
    </>
  );
}

const show = () => render(<SessionProvider><Probe /></SessionProvider>);
const state = () => screen.getByRole("status").textContent;
const press = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

// A fake /me that answers for each login only when the test says so.
function slowLogins() {
  const answer: Record<string, () => Promise<void>> = {};
  vi.stubGlobal("fetch", vi.fn((_url: string, init: RequestInit) => new Promise((resolve) => {
    const login = (init.headers as Record<string, string>)["X-Dev-User"];
    const body = { user_id: `id of ${login}`, phone: login, roles: [], telegram: false };
    answer[login] = () => act(async () => resolve({ ok: true, status: 200, json: async () => body }));
  })));
  return answer;
}

test("each role has a home of its own", () => {
  expect([EARNER, CAREGIVER, PARENT].map(homeOf)).toEqual(["/family/f1", "/family/f1", "/parent/p1"]);
});

test("there is a demo login for each role, with a synthetic number", () => {
  expect(DEMO_LOGINS.map((d) => d.role)).toEqual(["earner", "caregiver", "parent"]);
  for (const { phone } of DEMO_LOGINS) expect(phone).toMatch(/^\+91980000000\d$/);
});

test("signing in is remembered in this browser, and signing out forgets it", async () => {
  const answer = slowLogins();
  show();
  expect(state()).toBe("signed out, not loaded, no error");

  press("A");
  expect(getDevPhone()).toBe(A);
  await answer[A]();
  expect(state()).toBe(`${A}, id of ${A}, no error`);

  press("Sign out");
  expect(getDevPhone()).toBeNull();
  expect(state()).toBe("signed out, not loaded, no error");
});

test("a slow answer for one login never shows under the next", async () => {
  const answer = slowLogins();
  show();
  press("A");
  press("Sign out");
  press("B");

  await answer[A](); // comes only now
  expect(state()).toBe(`${B}, not loaded, no error`);

  await answer[B]();
  expect(state()).toBe(`${B}, id of ${B}, no error`);
});

test("without a connection it says so", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("Failed to fetch"); }));
  setDevPhone(A);

  show();

  await waitFor(() => expect(state()).toContain("Can't reach CareBridge. Check your connection."));
});

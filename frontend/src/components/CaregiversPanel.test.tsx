import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { TelegramOn } from "../telegram";
import { fakeFetch } from "../test/fakeFetch";
import type { Member } from "../types";
import CaregiversPanel from "./CaregiversPanel";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const earner: Member = {
  id: "m1", name: "Rahul", role: "owner", phone: "+919800000001",
  telegram_connected: true, has_login: true,
};
const caregiver: Member = {
  id: "m2", name: "Asha", role: "caregiver", phone: "+919800000003",
  telegram_connected: false, has_login: false,
};

test("lists members and whether they have signed in", async () => {
  fakeFetch({ "GET /families/f1/members": { body: [earner, caregiver] } });

  render(<CaregiversPanel familyId="f1" isOwner={false} />);

  expect(await screen.findByText("Asha")).toBeTruthy();
  expect(screen.getByText("Earner")).toBeTruthy();
  expect(screen.getByText("Invited, not yet")).toBeTruthy();
  expect(screen.queryByText("Telegram alerts")).toBeNull(); // Telegram is switched off
  expect(screen.queryByText("Not connected")).toBeNull();
  expect(screen.queryByText("Add a caregiver")).toBeNull(); // only the earner invites
});

test("with Telegram on, it says who has connected it", async () => {
  fakeFetch({ "GET /families/f1/members": { body: [earner, caregiver] } });

  render(<TelegramOn.Provider value><CaregiversPanel familyId="f1" isOwner /></TelegramOn.Provider>);

  expect(await screen.findByText("Not connected")).toBeTruthy();
  expect(screen.getByText("Connected")).toBeTruthy();
  expect(screen.getByText("Telegram alerts")).toBeTruthy();
});

test("the earner invites a caregiver by phone", async () => {
  let members = [earner];
  const calls = fakeFetch({
    "GET /families/f1/members": () => ({ body: members }),
    "POST /families/f1/caregivers": () => {
      members = [earner, caregiver];
      return { status: 201, body: caregiver };
    },
  });
  render(<CaregiversPanel familyId="f1" isOwner />);
  await screen.findByText("Rahul");

  fireEvent.change(screen.getByLabelText("Caregiver's name"), { target: { value: "Asha" } });
  fireEvent.change(screen.getByLabelText("Caregiver's phone number"), { target: { value: "+919800000003" } });
  fireEvent.click(screen.getByRole("button", { name: "Add caregiver" }));

  expect(await screen.findByText("Asha")).toBeTruthy();
  const post = calls.find((c) => c.method === "POST")!;
  expect(JSON.parse(post.init.body as string)).toEqual({ name: "Asha", phone: "+919800000003" });
});

test("a phone already in the family is refused with the API's reason", async () => {
  fakeFetch({
    "GET /families/f1/members": { body: [earner] },
    "POST /families/f1/caregivers": {
      status: 409, body: { detail: "This phone number is already in the family" },
    },
  });
  render(<CaregiversPanel familyId="f1" isOwner />);
  await screen.findByText("Rahul");

  fireEvent.change(screen.getByLabelText("Caregiver's name"), { target: { value: "Rahul again" } });
  fireEvent.change(screen.getByLabelText("Caregiver's phone number"), { target: { value: "+919800000001" } });
  fireEvent.click(screen.getByRole("button", { name: "Add caregiver" }));

  expect(await screen.findByText("This phone number is already in the family")).toBeTruthy();
});

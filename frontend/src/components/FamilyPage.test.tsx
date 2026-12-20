import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import type { Family } from "../types";
import FamilyPage from "./FamilyPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const family = (role: string): Family => ({
  id: "f1", name: "Test family", role,
  parents: [{
    id: "p1", name: "Sunita", phone: "+919800000002", language: "hi", consent_status: "pending",
    morning_time: "08:00:00", afternoon_time: "14:00:00", night_time: "21:00:00",
  }],
});

test("first visit asks to create a family", async () => {
  const calls = fakeFetch({ "POST /families": { status: 201, body: {} } });
  const onChanged = vi.fn();
  render(<FamilyPage family={null} isOwner onChanged={onChanged} onOpen={() => {}} />);

  fireEvent.change(screen.getByLabelText("Family name"), { target: { value: "Test family" } });
  fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Rahul" } });
  fireEvent.click(screen.getByText("Create"));

  await vi.waitFor(() => expect(onChanged).toHaveBeenCalled());
  expect(JSON.parse(calls[0].init.body as string)).toEqual({ name: "Test family", owner_name: "Rahul" });
});

// What the family page's parts load: alerts, your Telegram link, the members.
const PARTS = {
  "GET /families/f1/alerts?only_open=true": { body: [] },
  "GET /families/f1/telegram-link": { body: { url: "https://t.me/b?start=m_x", connected: true } },
  "GET /families/f1/members": { body: [] },
};

test("clicking a parent opens them", () => {
  fakeFetch(PARTS);
  const onOpen = vi.fn();
  render(<FamilyPage family={family("owner")} isOwner onChanged={() => {}} onOpen={onOpen} />);

  fireEvent.click(screen.getByText("Sunita"));

  expect(onOpen).toHaveBeenCalledWith(family("owner").parents[0]);
});

test("a caregiver sees the family and its members, but no add-parent form", async () => {
  const calls = fakeFetch(PARTS);
  render(<FamilyPage family={family("caregiver")} isOwner={false} onChanged={() => {}}
                     onOpen={() => {}} />);

  expect(screen.queryByText("Add a parent")).toBeNull();
  expect(screen.getByText("Sunita")).toBeTruthy();
  expect(screen.getByText("Family members")).toBeTruthy();
  await vi.waitFor(() => expect(calls.some((c) => c.path === "/families/f1/members")).toBe(true));
});

test("server errors are shown", async () => {
  fakeFetch({ ...PARTS, "POST /families/f1/parents": { status: 422, body: { detail: [{ msg: "Value error, phone must look like +919800000001" }] } } });
  render(<FamilyPage family={family("owner")} isOwner onChanged={() => {}} onOpen={() => {}} />);

  fireEvent.change(screen.getAllByLabelText("Name")[0], { target: { value: "Ramesh" } });
  fireEvent.change(screen.getAllByLabelText("Phone number")[0], { target: { value: "123" } });
  fireEvent.click(screen.getByText("Add"));

  expect(await screen.findByText("phone must look like +919800000001")).toBeTruthy();
});

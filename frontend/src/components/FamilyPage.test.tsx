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
  render(<FamilyPage families={[]} onChanged={onChanged} onOpen={() => {}} />);

  fireEvent.change(screen.getByLabelText("Family name"), { target: { value: "Test family" } });
  fireEvent.change(screen.getByLabelText("Your name"), { target: { value: "Rahul" } });
  fireEvent.click(screen.getByText("Create"));

  await vi.waitFor(() => expect(onChanged).toHaveBeenCalled());
  expect(JSON.parse(calls[0].init.body as string)).toEqual({ name: "Test family", owner_name: "Rahul" });
});

const NO_ALERTS = {
  "GET /families/f1/alerts?only_open=true": { body: [] },
  "GET /families/f1/telegram-link": { body: { url: "https://t.me/b?start=m_x", connected: true } },
};

test("clicking a parent opens them", () => {
  fakeFetch(NO_ALERTS);
  const onOpen = vi.fn();
  render(<FamilyPage families={[family("owner")]} onChanged={() => {}} onOpen={onOpen} />);

  fireEvent.click(screen.getByText("Sunita"));

  expect(onOpen).toHaveBeenCalledWith(family("owner").parents[0]);
});

test("only the owner sees the add-parent form", () => {
  fakeFetch(NO_ALERTS);
  render(<FamilyPage families={[family("helper")]} onChanged={() => {}} onOpen={() => {}} />);

  expect(screen.queryByText("Add a parent")).toBeNull();
});

test("server errors are shown", async () => {
  fakeFetch({ ...NO_ALERTS, "POST /families/f1/parents": { status: 422, body: { detail: [{ msg: "Value error, phone must look like +919800000001" }] } } });
  render(<FamilyPage families={[family("owner")]} onChanged={() => {}} onOpen={() => {}} />);

  fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Ramesh" } });
  fireEvent.change(screen.getByLabelText("WhatsApp number"), { target: { value: "123" } });
  fireEvent.click(screen.getByText("Add"));

  expect(await screen.findByText("phone must look like +919800000001")).toBeTruthy();
});

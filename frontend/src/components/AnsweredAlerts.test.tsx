import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { ALERTS_CHANGED } from "../alerts";
import { MISSED_DOSE, SUNITA } from "../test/app";
import { fakeFetch } from "../test/fakeFetch";
import type { Alert } from "../types";
import AnsweredAlerts from "./AnsweredAlerts";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const GET = "GET /families/f1/alerts";
const show = () => render(<AnsweredAlerts familyId="f1" parents={[SUNITA]} />);
const answered = (over: Partial<Alert>): Alert =>
  ({ ...MISSED_DOSE, status: "acknowledged", acknowledged_at: "2026-12-17T05:00:00Z", ...over });

test("lists only answered alerts, and how each one was answered", async () => {
  fakeFetch({ [GET]: { body: [
    MISSED_DOSE, // still open, so it isn't here
    answered({ id: "a2" }),
    answered({ id: "a3", kind: "sos", resolution: "on_it" }),
    answered({ id: "a4", kind: "sos", resolution: "false_alarm" }),
  ] } });
  show();

  expect(await screen.findAllByRole("listitem")).toHaveLength(3);
  expect(screen.getByText("Seen · 17 Dec, 10:30")).toBeTruthy();
  expect(screen.getByText("Someone went · 17 Dec, 10:30")).toBeTruthy();
  expect(screen.getByText("False alarm · 17 Dec, 10:30")).toBeTruthy();
});

test("an alert answered anywhere in the app shows here at once", async () => {
  let alerts: Alert[] = [];
  fakeFetch({ [GET]: () => ({ body: alerts }) });
  show();
  expect(await screen.findByText("None yet.")).toBeTruthy();

  alerts = [answered({})];
  window.dispatchEvent(new Event(ALERTS_CHANGED));

  expect(await screen.findByText(/^Seen/)).toBeTruthy();
});

test("a failed load is said, not shown as none", async () => {
  fakeFetch({ [GET]: { status: 500, body: { detail: "Server error" } } });
  show();

  expect((await screen.findByRole("alert")).textContent).toBe("Server error");
  expect(screen.queryByText("None yet.")).toBeNull();
});

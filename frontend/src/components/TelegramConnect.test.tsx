import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { TelegramOn } from "../telegram";
import { fakeFetch } from "../test/fakeFetch";
import TelegramConnect from "./TelegramConnect";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const PATH = "/parents/p1/telegram-link";
const URL_ = "https://t.me/test_bot?start=p_abc";

const show = (instructions = "", on = true) => render(
  <TelegramOn.Provider value={on}>
    <TelegramConnect path={PATH} who="Sunita" instructions={instructions} />
  </TelegramOn.Provider>,
);

test("shows nothing and asks for nothing while Telegram is switched off", () => {
  const calls = fakeFetch({ [`GET ${PATH}`]: { body: { url: URL_, connected: false } } });

  const { container } = show("Send them this link.", false);

  expect(container.textContent).toBe("");
  expect(calls).toEqual([]);
});

test("shows the Start link and copies it", async () => {
  fakeFetch({ [`GET ${PATH}`]: { body: { url: URL_, connected: false } } });
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });

  show("Send them this link.");

  expect(await screen.findByText(URL_)).toBeTruthy();
  fireEvent.click(screen.getByText("Copy link"));
  await waitFor(() => expect(writeText).toHaveBeenCalledWith(URL_));
  expect(await screen.findByText("Copied")).toBeTruthy();
});

test("says when Telegram is already connected", async () => {
  fakeFetch({ [`GET ${PATH}`]: { body: { url: URL_, connected: true } } });

  show();

  expect(await screen.findByText("Telegram connected")).toBeTruthy();
  expect(screen.getByText(/Sunita/)).toBeTruthy();
  expect(screen.queryByText(URL_)).toBeNull();
});

test("shows the server's reason when Telegram isn't set up", async () => {
  fakeFetch({ [`GET ${PATH}`]: { status: 503, body: { detail: "Telegram is not configured" } } });

  show();

  expect(await screen.findByText("Telegram: Telegram is not configured")).toBeTruthy();
});

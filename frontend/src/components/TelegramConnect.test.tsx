import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { fakeFetch } from "../test/fakeFetch";
import TelegramConnect from "./TelegramConnect";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const PATH = "/parents/p1/telegram-link";
const URL_ = "https://t.me/test_bot?start=p_abc";

test("shows the Start link and copies it", async () => {
  fakeFetch({ [`GET ${PATH}`]: { body: { url: URL_, connected: false } } });
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { clipboard: { writeText } });

  render(<TelegramConnect path={PATH} who="Sunita" instructions="Send them this link." />);

  expect(await screen.findByText(URL_)).toBeTruthy();
  fireEvent.click(screen.getByText("Copy link"));
  await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith(URL_));
  expect(await screen.findByText("Copied")).toBeTruthy();
});

test("says when Telegram is already connected", async () => {
  fakeFetch({ [`GET ${PATH}`]: { body: { url: URL_, connected: true } } });

  render(<TelegramConnect path={PATH} who="Sunita" instructions="" />);

  expect(await screen.findByText("Telegram connected")).toBeTruthy();
  expect(screen.getByText(/Sunita/)).toBeTruthy();
  expect(screen.queryByText(URL_)).toBeNull();
});

test("shows the server's reason when Telegram isn't set up", async () => {
  fakeFetch({ [`GET ${PATH}`]: { status: 503, body: { detail: "Telegram is not configured" } } });

  render(<TelegramConnect path={PATH} who="Sunita" instructions="" />);

  expect(await screen.findByText("Telegram: Telegram is not configured")).toBeTruthy();
});

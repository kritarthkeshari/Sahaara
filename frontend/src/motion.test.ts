import { cleanup, render } from "@testing-library/react";
import { createElement, useRef } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { progressOf, tiltFor, useMotion, useScrollProgress } from "./motion";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("progress runs from 0 at the section's top to 1 when its end is reached", () => {
  // A 3000px section on an 1000px screen has 2000px of travel.
  expect(progressOf(100, 3000, 1000)).toBe(0); // not reached yet
  expect(progressOf(0, 3000, 1000)).toBe(0);
  expect(progressOf(-1000, 3000, 1000)).toBe(0.5);
  expect(progressOf(-2000, 3000, 1000)).toBe(1);
  expect(progressOf(-5000, 3000, 1000)).toBe(1); // scrolled past
});

test("a section no taller than the screen is either not started or finished", () => {
  expect(progressOf(50, 800, 1000)).toBe(0);
  expect(progressOf(0, 800, 1000)).toBe(1);
});

test("tilt leans towards the pointer, at most the given angle", () => {
  expect(tiltFor(50, 50, 100, 100)).toEqual({ rx: 0, ry: 0 }); // centre: flat
  expect(tiltFor(100, 50, 100, 100)).toEqual({ rx: 0, ry: 6 }); // right edge
  expect(tiltFor(0, 0, 100, 100, 10)).toEqual({ rx: 10, ry: -10 }); // top left
  expect(tiltFor(5, 5, 0, 0)).toEqual({ rx: 0, ry: 0 }); // no size: no tilt
});

function MotionRoot() {
  const ref = useRef<HTMLElement>(null);
  useMotion(ref);
  return createElement("main", { ref, "data-testid": "root" }, createElement("div", { className: "card" }, "x"));
}

test("without IntersectionObserver nothing is hidden", () => {
  vi.stubGlobal("IntersectionObserver", undefined);
  const { getByTestId } = render(createElement(MotionRoot));
  expect(getByTestId("root").classList.contains("motion-ready")).toBe(false);
});

test("with IntersectionObserver, cards are watched and shown once seen", () => {
  const observed: Element[] = [];
  let report: (entries: { target: Element; isIntersecting: boolean }[]) => void = () => {};
  class FakeObserver {
    constructor(cb: typeof report) { report = cb; }
    observe(el: Element) { observed.push(el); }
    unobserve() {}
    disconnect() {}
  }
  vi.stubGlobal("IntersectionObserver", FakeObserver);
  const { getByTestId, getByText } = render(createElement(MotionRoot));

  expect(getByTestId("root").classList.contains("motion-ready")).toBe(true);
  const card = getByText("x");
  expect(observed).toContain(card);
  report([{ target: card, isIntersecting: true }]);
  expect(card.classList.contains("in-view")).toBe(true);
});

test("reduced motion turns everything off", () => {
  vi.stubGlobal("IntersectionObserver", class { observe() {} disconnect() {} });
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce") }));
  const { getByTestId } = render(createElement(MotionRoot));
  expect(getByTestId("root").classList.contains("motion-ready")).toBe(false);
});

function Scene() {
  const ref = useRef<HTMLElement>(null);
  useScrollProgress(ref);
  return createElement("section", { ref, "data-testid": "scene" });
}

test("scroll progress is written to --p", () => {
  const { getByTestId } = render(createElement(Scene));
  // jsdom lays nothing out: the box is 0 high at the top, so the scene counts as finished.
  expect(getByTestId("scene").style.getPropertyValue("--p")).toBe("1.0000");
});

test("with reduced motion the scene is shown finished", () => {
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("reduce") }));
  const { getByTestId } = render(createElement(Scene));
  expect(getByTestId("scene").style.getPropertyValue("--p")).toBe("1");
});

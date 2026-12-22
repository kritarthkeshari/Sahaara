import { useEffect, type RefObject } from "react";

// Motion for the whole web app, written by hand (no animation library):
//   - scroll reveal: cards fade and tip up in 3D as they scroll into view
//   - tilt and glow: a card leans towards the pointer and a soft light follows it
//   - scroll progress: a number from 0 to 1 that the landing page's 3D scene reads
// Everything is off when the reader's system asks for reduced motion, and the
// page works the same without any of it (it only adds classes and CSS variables).

export function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// How far a tall "sticky" section has been scrolled through, from 0 (its top
// reaches the top of the screen) to 1 (its bottom reaches the bottom).
export function progressOf(top: number, height: number, viewport: number): number {
  const travel = height - viewport;
  if (travel <= 0) return top <= 0 ? 1 : 0;
  return Math.min(1, Math.max(0, -top / travel));
}

// Tilt in degrees for a pointer at (x, y) inside a box: the box leans towards
// the pointer, at most `max` degrees each way.
export function tiltFor(x: number, y: number, width: number, height: number, max = 6) {
  const dx = width ? x / width - 0.5 : 0; // -0.5 (left edge) .. 0.5 (right edge)
  const dy = height ? y / height - 0.5 : 0;
  const round = (n: number) => +n.toFixed(2) + 0; // "+ 0" turns -0 into 0
  return { rx: round(-dy * 2 * max), ry: round(dx * 2 * max) };
}

// Elements that get the scroll reveal.
const REVEAL = ".card, .reveal, .trend-cell";

// Turns on reveal, tilt and glow for everything inside `root`. Call once, in App.
export function useMotion(root: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const el = root.current;
    if (!el || prefersReducedMotion() || typeof IntersectionObserver === "undefined") return;

    // 1. Scroll reveal. `motion-ready` is what hides cards before they are seen,
    //    so without this code (tests, old browsers) nothing is ever hidden.
    el.classList.add("motion-ready");
    const seen = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in-view");
          seen.unobserve(entry.target);
        }
      }
    }, { threshold: 0.08, rootMargin: "0px 0px -40px 0px" });
    const watch = () => el.querySelectorAll(`${REVEAL}`).forEach((node) => {
      if (!node.classList.contains("in-view")) seen.observe(node);
    });
    watch();
    // Screens change without a page load, so watch for new cards too.
    const added = new MutationObserver(watch);
    added.observe(el, { childList: true, subtree: true });

    // 2. Tilt (elements with class "tilt") and the pointer glow (any card).
    let frame = 0;
    const onMove = (event: PointerEvent) => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        const target = event.target instanceof Element ? event.target : null;
        const card = target?.closest<HTMLElement>(".card, .tilt");
        if (!card) return;
        const box = card.getBoundingClientRect();
        const x = event.clientX - box.left;
        const y = event.clientY - box.top;
        card.style.setProperty("--mx", `${x}px`);
        card.style.setProperty("--my", `${y}px`);
        if (card.classList.contains("tilt")) {
          const { rx, ry } = tiltFor(x, y, box.width, box.height);
          card.style.setProperty("--rx", `${rx}deg`);
          card.style.setProperty("--ry", `${ry}deg`);
        }
      });
    };
    // Put a tilted card back when the pointer leaves it.
    const onOut = (event: PointerEvent) => {
      const card = event.target instanceof Element ? event.target.closest<HTMLElement>(".tilt") : null;
      if (card && !card.contains(event.relatedTarget as Node | null)) {
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ry", "0deg");
      }
    };
    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerout", onOut);

    return () => {
      seen.disconnect();
      added.disconnect();
      el.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerout", onOut);
      cancelAnimationFrame(frame);
      el.classList.remove("motion-ready");
    };
  }, [root]);
}

// Keeps the CSS variable --p on `ref` equal to the section's scroll progress
// (see progressOf). The 3D scene's transforms are written in CSS using --p.
export function useScrollProgress(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (prefersReducedMotion()) {
      el.style.setProperty("--p", "1"); // show the finished scene, no movement
      return;
    }
    let frame = 0;
    const update = () => {
      frame = 0;
      const box = el.getBoundingClientRect();
      el.style.setProperty("--p", progressOf(box.top, box.height, window.innerHeight).toFixed(4));
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      cancelAnimationFrame(frame);
    };
  }, [ref]);
}

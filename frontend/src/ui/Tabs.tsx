import type { LucideIcon } from "lucide-react";
import { useEffect, useRef } from "react";
import { NavLink, useLocation } from "react-router";

// A row of tabs with an icon each. Every tab is a link to a page of its own, so Back,
// reload and bookmarks work. On a phone the row scrolls sideways.

export type Tab = { to: string; label: string; icon: LucideIcon; end?: boolean };

export function Tabs({ label, tabs }: { label: string; tabs: Tab[] }) {
  const nav = useRef<HTMLElement>(null);
  const { pathname } = useLocation();

  // Keep the open tab in view when the row is wider than the screen.
  useEffect(() => {
    const row = nav.current;
    const open = row?.querySelector<HTMLElement>(".active");
    if (row && open) row.scrollLeft = open.offsetLeft - (row.clientWidth - open.offsetWidth) / 2;
  }, [pathname]);

  return (
    <nav className="tabs" aria-label={label} ref={nav}>
      {tabs.map(({ to, label: text, icon: Icon, end }) => (
        <NavLink key={to} to={to} end={end}>
          <Icon aria-hidden="true" />
          {text}
        </NavLink>
      ))}
    </nav>
  );
}

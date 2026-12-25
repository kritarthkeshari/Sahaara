import { Activity, Bell, CalendarDays, LayoutGrid, MessageCircle, Users, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useOutletContext, useParams } from "react-router";
import { api, ApiError } from "../api";
import RemindersPaused from "../components/RemindersPaused";
import SosAlarm from "../components/SosAlarm";
import NotYoursPage from "../pages/NotYoursPage";
import { homeOf, useMe } from "../session";
import type { Family, Role } from "../types";
import { Avatar, ErrorBoundary, ErrorNote, Loading, Logo } from "../ui";
import Account from "./Account";
import { useOpenAlerts, useUnopenedChat } from "./counts";

// The frame around every page of the earner and the caregivers: the menu on the left (at
// the bottom of the screen on a phone) and the page in a white panel. `isOwner` hides
// what only the earner may do. The API refuses those actions anyway (403), so hiding them
// keeps the screen clear; it isn't the security check.

export type FamilyContext = {
  family: Family;
  isOwner: boolean;
  reload: () => void; // the family changed, for example a parent was added
};

// For the pages inside this layout.
export const useFamily = () => useOutletContext<FamilyContext>();

export default function FamilyLayout() {
  const { familyId } = useParams();
  const role = useMe().roles.find((r) => r.role !== "parent" && r.family_id === familyId);
  // Someone else's family, or an address with a mistake in it.
  return role ? <Frame key={role.family_id} role={role} /> : <NotYoursPage />;
}

function Frame({ role }: { role: Role }) {
  const home = homeOf(role);
  const isOwner = role.role === "earner";
  const { pathname } = useLocation();
  const [family, setFamily] = useState<Family | null>(null);
  const [error, setError] = useState<string | null>(null);
  const alerts = useOpenAlerts(role.family_id);
  const messages = useUnopenedChat(role.role, role.family_id, pathname === `${home}/chat`);

  const load = useCallback(() => {
    api<Family[]>("/families")
      .then((all) => {
        setFamily(all.find((f) => f.id === role.family_id) ?? null);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the family"));
  }, [role.family_id]);

  // Again every minute: a parent may have said yes to reminders meanwhile.
  useEffect(() => {
    load();
    const timer = setInterval(load, 60_000);
    return () => clearInterval(timer);
  }, [load]);

  return (
    <div className="shell">
      <aside className="sidebar">
        <Logo to={home} />
        <nav className="menu" aria-label="Family">
          <MenuLink to={home} end icon={LayoutGrid} text="Overview" />
          <MenuLink to={`${home}/alerts`} icon={Bell} text="Alerts" count={alerts} waiting="open" />
          <MenuLink to={`${home}/chat`} icon={MessageCircle} text="Chat" count={messages} waiting="new" />
          <MenuLink to={`${home}/people`} icon={Users} text="People" />
          {isOwner && <MenuLink to={`${home}/ops`} icon={Activity} text="Ops" />}
        </nav>
        {family && family.parents.length > 0 && (
          <nav className="menu parents-menu" aria-label="Parents">
            <h2>Parents</h2>
            {family.parents.map((p) => (
              <NavLink key={p.id} to={`${home}/parents/${p.id}`}>
                <Avatar name={p.name} size="sm" />
                <span>{p.name}</span>
              </NavLink>
            ))}
          </nav>
        )}
        <Account role={role} />
      </aside>

      <div className="panel">
        <TopBar />
        <main>
          <RemindersPaused />
          <ErrorBoundary at={pathname}>
            {family
              ? <Outlet context={{ family, isOwner, reload: load } satisfies FamilyContext} />
              : error ? <ErrorNote>{error}</ErrorNote> : <Loading />}
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
}

// One line of the menu. `count` shows as a dot with a number, read out as "2 new".
function MenuLink({ to, end, icon: Icon, text, count = 0, waiting }: {
  to: string; end?: boolean; icon: LucideIcon; text: string; count?: number; waiting?: string;
}) {
  return (
    <NavLink to={to} end={end}>
      <Icon aria-hidden="true" />
      <span>{text}</span>
      {count > 0 && <span className="count" aria-label={`${count} ${waiting}`}>{count}</span>}
    </NavLink>
  );
}

export function greeting(hour: number): string {
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}

function TopBar() {
  const now = new Date();
  return (
    <div className="topbar">
      <b>{greeting(now.getHours())}</b>
      <div className="topbar-end">
        {/* Rings over any page when a parent calls for help. */}
        <SosAlarm />
        <span className="date">
          <CalendarDays aria-hidden="true" />
          {now.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "long" })}
        </span>
      </div>
    </div>
  );
}

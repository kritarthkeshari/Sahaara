import { HeartPulse, House } from "lucide-react";
import { NavLink, Outlet, useLocation, useOutletContext, useParams } from "react-router";
import HelpButton from "../components/HelpButton";
import NotYoursPage from "../pages/NotYoursPage";
import { homeOf, useMe } from "../session";
import type { Role } from "../types";
import { Bilingual, ErrorBoundary, Logo } from "../ui";
import Account from "./Account";
import { useUnopenedChat } from "./counts";
import MemberAlarm from "./MemberAlarm";

// The frame around the parent's own pages (SCOPE S10): the greeting and the help button
// are on every page, and there are only two pages to choose from. Hindi first with English
// beside it, big text and big buttons on purpose.

export type ParentContext = { parentId: string; familyId: string };

// For the pages inside this layout.
export const useOwnRecord = () => useOutletContext<ParentContext>();

export default function ParentLayout() {
  const { parentId } = useParams();
  const role = useMe().roles.find((r) => r.role === "parent" && r.parent_id === parentId);
  return role ? <Frame key={parentId} role={role} parentId={parentId!} /> : <NotYoursPage />;
}

function Frame({ role, parentId }: { role: Role; parentId: string }) {
  const home = homeOf(role);
  const { pathname } = useLocation();
  // On the other page a new reminder still chimes, and shows as a number on "Home".
  const messages = useUnopenedChat("parent", role.family_id, pathname === home);
  return (
    <div className="parent-app">
      <header className="parent-bar">
        <Logo to={home} />
        <MemberAlarm />
        <Account role={role} />
      </header>
      <main>
        <div className="parent-top">
          <h1>नमस्ते, {role.parent_name}</h1>
          <HelpButton parentId={parentId} />
        </div>
        <nav className="parent-menu" aria-label="मेनू · Menu">
          <NavLink to={home} end>
            <House aria-hidden="true" /><Bilingual>घर · Home</Bilingual>
            {messages > 0 && <span className="count" aria-label={`${messages} new`}>{messages}</span>}
          </NavLink>
          <NavLink to={`${home}/health`}>
            <HeartPulse aria-hidden="true" /><Bilingual>मेरी सेहत · My health</Bilingual>
          </NavLink>
        </nav>
        <ErrorBoundary at={pathname} inHindi>
          <Outlet context={{ parentId, familyId: role.family_id } satisfies ParentContext} />
        </ErrorBoundary>
      </main>
    </div>
  );
}

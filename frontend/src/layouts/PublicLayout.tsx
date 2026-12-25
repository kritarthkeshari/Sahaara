import { ArrowRight, Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import HealthStatus from "../components/HealthStatus";
import { useSession } from "../session";
import { ButtonLink, ErrorBoundary, Logo } from "../ui";
import MemberAlarm from "./MemberAlarm";

// The frame around the public pages: the menu on top, and the footer.

const PAGES = [
  { to: "/features", text: "Features" },
  { to: "/how-it-works", text: "How it works" },
  { to: "/safety", text: "Safety" },
];

export default function PublicLayout() {
  const { phone } = useSession();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false); // the menu on a phone
  useEffect(() => setOpen(false), [pathname]);

  return (
    <div className="public">
      <header className="site-head">
        <div className="wrap site-bar">
          <Logo to="/" />
          <button type="button" className="menu-toggle" aria-expanded={open} aria-controls="site-menu"
                  aria-label={open ? "Close the menu" : "Open the menu"} onClick={() => setOpen(!open)}>
            {open ? <X aria-hidden="true" /> : <Menu aria-hidden="true" />}
          </button>
          <nav id="site-menu" className={open ? "site-menu open" : "site-menu"} aria-label="CareBridge">
            {PAGES.map((p) => <NavLink key={p.to} to={p.to}>{p.text}</NavLink>)}
            <MemberAlarm />
            {phone
              ? <ButtonLink to="/start" variant="primary">Open the app</ButtonLink>
              : <ButtonLink to="/signin" variant="primary">Sign in</ButtonLink>}
          </nav>
        </div>
      </header>

      <main><ErrorBoundary at={pathname}><Outlet /></ErrorBoundary></main>

      <footer className="site-foot">
        <div className="wrap">
          <div className="foot-top">
            <div className="foot-call">
              <h2>Care that reaches home, <em>on time.</em></h2>
              <Link to="/signin" className="round-link" aria-label="Try the demo family">
                <ArrowRight aria-hidden="true" />
              </Link>
            </div>
            <nav aria-label="Pages">
              <h3>CareBridge</h3>
              {PAGES.map((p) => <Link key={p.to} to={p.to}>{p.text}</Link>)}
            </nav>
            <nav aria-label="The app">
              <h3>The app</h3>
              <Link to="/signin">Sign in</Link>
              <Link to="/signin">Try the demo family</Link>
            </nav>
          </div>
          <div className="foot-bottom">
            <Logo to="/" />
            <p>The demo family, its messages and its medicines are made up.</p>
            <HealthStatus />
          </div>
        </div>
      </footer>
    </div>
  );
}

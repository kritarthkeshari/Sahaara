import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, getDevPhone, setDevPhone } from "./api";
import FamilyHome from "./components/FamilyHome";
import HealthStatus from "./components/HealthStatus";
import Landing from "./components/Landing";
import ParentHome from "./components/ParentHome";
import SosAlarm from "./components/SosAlarm";
import { useMotion } from "./motion";
import { TelegramOn } from "./telegram";
import type { Me, Role, RoleName } from "./types";

// The web app for all three logins. After sign-in, GET /me says which roles
// this login has: one role opens straight away, several show a picker.
//   earner     the family dashboard: approves, invites, sees everything, Ops
//   caregiver  the same dashboard without the earner-only actions
//   parent     their own screen: help button, the chat with their reminders, today's medicines
// Plain state instead of a router: there are only a few screens.

// Synthetic demo logins, created by backend/app/services/demo_seed.py.
// No real person has these numbers; tests and the reviewer demo use them.
export const DEMO_LOGINS: { phone: string; role: RoleName }[] = [
  { phone: "+919800000001", role: "earner" },
  { phone: "+919800000003", role: "caregiver" },
  { phone: "+919800000002", role: "parent" },
];

export const ROLE_TEXT: Record<RoleName, string> = {
  earner: "Earner (family owner)",
  caregiver: "Caregiver",
  parent: "Parent",
};

export default function App() {
  const [phone, setPhone] = useState(getDevPhone());
  const [me, setMe] = useState<Me | null>(null);
  const [role, setRole] = useState<Role | null>(null);
  const [error, setError] = useState<string | null>(null);
  const root = useRef<HTMLElement>(null);
  useMotion(root);

  const loadMe = useCallback(() => {
    api<Me>("/me")
      .then((found) => {
        setMe(found);
        // Keep the role that's open; with exactly one role, open it.
        setRole((open) => open ?? (found.roles.length === 1 ? found.roles[0] : null));
      })
      .catch((e: ApiError) => setError(e.detail));
  }, []);

  useEffect(() => {
    if (phone) loadMe();
  }, [phone, loadMe]);

  function signIn(value: string) {
    setDevPhone(value);
    setError(null);
    setPhone(value);
  }

  function signOut() {
    setDevPhone(null);
    setPhone(null);
    setMe(null);
    setRole(null);
    setError(null);
  }

  let screen;
  if (!phone) {
    screen = <Landing><SignIn onSignIn={signIn} /></Landing>;
  } else if (!me) {
    screen = error ? <p role="alert">{error}</p> : <Loading />;
  } else if (me.roles.length === 0) {
    // A new login with no family yet: creating one makes them its earner.
    screen = <FamilyHome familyId={null} isOwner onChanged={loadMe} />;
  } else if (!role) {
    screen = <RolePicker roles={me.roles} onPick={setRole} />;
  } else if (role.role === "parent" && role.parent_id) {
    screen = <ParentHome parentId={role.parent_id} familyId={role.family_id} />;
  } else {
    screen = (
      <FamilyHome key={`${role.role}-${role.family_id}`} familyId={role.family_id}
                  isOwner={role.role === "earner"} onChanged={loadMe} />
    );
  }

  // The SOS alarm rings for anyone who is a member of a family (earner or
  // caregiver), whichever role is open.
  const isMember = me?.roles.some((r) => r.role !== "parent") ?? false;

  return (
    <main className={phone ? "app" : "app signed-out"} ref={root}>
      <header className="topbar">
        <h1 className="brand">
          <span className="logo" aria-hidden="true" />
          <span>CareBridge <small>medicine reminders and alerts for your family</small></span>
        </h1>
        {phone && (
          <nav className="nav">
            {isMember && <SosAlarm />}
            {role && (
              <span className="who">
                {ROLE_TEXT[role.role]} · {role.parent_name ?? role.family_name}
              </span>
            )}
            {role && me && me.roles.length > 1 && (
              <button onClick={() => setRole(null)}>Switch role</button>
            )}
            <button onClick={signOut}>Sign out</button>
          </nav>
        )}
      </header>
      {/* A new key replays the entrance animation when the screen changes. */}
      <div className="screen" key={role ? `${role.role}-${role.family_id}` : phone ? "picker" : "out"}>
        <TelegramOn.Provider value={me?.telegram ?? false}>{screen}</TelegramOn.Provider>
      </div>
      <footer>
        <HealthStatus />
      </footer>
    </main>
  );
}

function SignIn({ onSignIn }: { onSignIn: (phone: string) => void }) {
  return (
    <section className="card signin glass-card">
      <h2>Sign in</h2>
      <p className="muted small">Local development login. Phone OTP (Firebase) comes with the deploy.</p>
      <form onSubmit={(e) => {
        e.preventDefault();
        const value = String(new FormData(e.currentTarget).get("phone") ?? "").trim();
        if (value) onSignIn(value);
      }}>
        <label>Your phone <input name="phone" placeholder="+91…" required /></label>
        <button className="primary">Continue</button>
      </form>
      <p className="or">or try the synthetic demo family</p>
      <div className="choices">
        {DEMO_LOGINS.map((d) => (
          <button key={d.phone} onClick={() => onSignIn(d.phone)}>
            Demo {ROLE_TEXT[d.role].toLowerCase()} <span className="muted small">{d.phone}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

// A shimmering placeholder while the login loads.
function Loading() {
  return (
    <div className="loading" role="status" aria-label="Loading">
      <span className="skeleton" /><span className="skeleton" /><span className="skeleton short" />
    </div>
  );
}

function RolePicker({ roles, onPick }: { roles: Role[]; onPick: (role: Role) => void }) {
  return (
    <section className="card signin glass-card">
      <h2>Continue as</h2>
      <div className="choices">
        {roles.map((r) => (
          <button key={`${r.role}-${r.family_id}-${r.parent_id}`} onClick={() => onPick(r)}>
            {ROLE_TEXT[r.role]} <span className="muted small">{r.parent_name ?? r.family_name}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

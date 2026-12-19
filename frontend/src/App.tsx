import { useCallback, useEffect, useState } from "react";
import { api, ApiError, getDevPhone, setDevPhone } from "./api";
import FamilyPage from "./components/FamilyPage";
import HealthStatus from "./components/HealthStatus";
import OpsPage from "./components/OpsPage";
import ParentPage from "./components/ParentPage";
import ReviewScreen from "./components/ReviewScreen";
import type { Family, Parent } from "./types";

// The earner's dashboard. Screens: login -> family -> parent -> review, plus Ops.
// Plain state instead of a router: there are only a few screens.

// The synthetic demo account (seed data, tests and the reviewer demo use it).
export const DEMO_PHONE = "+919800000001";

export default function App() {
  const [phone, setPhone] = useState(getDevPhone());
  const [families, setFamilies] = useState<Family[] | null>(null);
  const [parent, setParent] = useState<Parent | null>(null);
  const [reviewId, setReviewId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"family" | "ops">("family");

  const loadFamilies = useCallback(() => {
    api<Family[]>("/families")
      .then(setFamilies)
      .catch((e: ApiError) => setError(e.detail));
  }, []);

  useEffect(() => {
    if (phone) loadFamilies();
  }, [phone, loadFamilies]);

  function logout() {
    setDevPhone(null);
    setPhone(null);
    setFamilies(null);
    setParent(null);
    setReviewId(null);
    setTab("family");
  }

  function signIn(value: string) {
    setDevPhone(value);
    setPhone(value);
  }

  let screen;
  if (!phone) {
    screen = (
      <section className="card signin">
        <h2>Sign in</h2>
        <p className="muted small">Local development login. Phone OTP (Firebase) comes with the deploy.</p>
        <form onSubmit={(e) => {
          e.preventDefault();
          const value = String(new FormData(e.currentTarget).get("phone") ?? "").trim();
          if (value) signIn(value);
        }}>
          <label>Your phone <input name="phone" placeholder="+91…" required /></label>
          <button className="primary">Continue</button>
        </form>
        <p className="or">or</p>
        <button onClick={() => signIn(DEMO_PHONE)}>Use the demo account ({DEMO_PHONE})</button>
      </section>
    );
  } else if (tab === "ops") {
    screen = <OpsPage />;
  } else if (reviewId) {
    screen = <ReviewScreen prescriptionId={reviewId} onDone={() => setReviewId(null)} />;
  } else if (parent) {
    screen = <ParentPage parent={parent} onReview={setReviewId} onBack={() => setParent(null)} />;
  } else if (families) {
    screen = <FamilyPage families={families} onChanged={loadFamilies} onOpen={setParent} />;
  } else {
    screen = <p>{error ?? "Loading…"}</p>;
  }

  return (
    <main className="app">
      <header className="topbar">
        <h1 className="brand">CareBridge <small>medicine reminders and alerts for your family</small></h1>
        {phone && (
          <nav className="nav">
            <button className={tab === "family" ? "active" : ""}
                    onClick={() => { setTab("family"); setParent(null); setReviewId(null); }}>
              Family
            </button>
            <button className={tab === "ops" ? "active" : ""} onClick={() => setTab("ops")}>Ops</button>
            <button onClick={logout}>Sign out</button>
          </nav>
        )}
      </header>
      {screen}
      <footer>
        <HealthStatus />
      </footer>
    </main>
  );
}

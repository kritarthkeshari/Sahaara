import { useCallback, useEffect, useState } from "react";
import { api, ApiError, getDevPhone, setDevPhone } from "./api";
import FamilyPage from "./components/FamilyPage";
import HealthStatus from "./components/HealthStatus";
import ParentPage from "./components/ParentPage";
import ReviewScreen from "./components/ReviewScreen";
import type { Family, Parent } from "./types";

// The earner's dashboard. Screens: login -> family -> parent -> review.
// Plain state instead of a router: there are only a few screens.

export default function App() {
  const [phone, setPhone] = useState(getDevPhone());
  const [families, setFamilies] = useState<Family[] | null>(null);
  const [parent, setParent] = useState<Parent | null>(null);
  const [reviewId, setReviewId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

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
  }

  let screen;
  if (!phone) {
    screen = (
      <form onSubmit={(e) => {
        e.preventDefault();
        const value = String(new FormData(e.currentTarget).get("phone") ?? "").trim();
        if (value) {
          setDevPhone(value);
          setPhone(value);
        }
      }}>
        <h2>Sign in</h2>
        <p>Local development login. Phone OTP (Firebase) comes with the deploy.</p>
        <label>Your phone <input name="phone" placeholder="+91…" required /></label>{" "}
        <button>Continue</button>
      </form>
    );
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
    <main style={{ fontFamily: "system-ui, sans-serif", padding: 24 }}>
      <header style={{ display: "flex", justifyContent: "space-between" }}>
        <h1>CareBridge</h1>
        {phone && <button onClick={logout}>Sign out</button>}
      </header>
      {screen}
      <footer style={{ marginTop: 40, color: "#666" }}>
        <HealthStatus />
      </footer>
    </main>
  );
}

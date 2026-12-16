import { useEffect, useState } from "react";

type Health = { status: string; database: boolean };

// Placeholder screen: shows whether the API and database are reachable.
// Real screens (doses, alerts, prescription review) come later.
export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/health")
      .then((res) => res.json())
      .then(setHealth)
      .catch(() => setError("Can't reach the API"));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: 24 }}>
      <h1>CareBridge</h1>
      {error && <p>{error}</p>}
      {health && (
        <p>
          API: {health.status} · Database: {health.database ? "up" : "down"}
        </p>
      )}
      {!health && !error && <p>Checking…</p>}
    </main>
  );
}

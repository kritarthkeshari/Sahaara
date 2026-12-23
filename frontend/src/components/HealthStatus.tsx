import { useEffect, useState } from "react";

// Small footer line: is the API up, and can it reach the database?

type Health = { status: string; database: boolean };

export default function HealthStatus() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/v1/health")
      .then((res) => res.json())
      .then(setHealth)
      .catch(() => setError("Can't reach the API"));
  }, []);

  if (error) return <p className="health down">{error}</p>;
  if (!health) return <p className="health">Checking…</p>;
  return (
    <p className={health.status === "ok" ? "health up" : "health down"}>
      API: {health.status} · Database: {health.database ? "up" : "down"}
    </p>
  );
}

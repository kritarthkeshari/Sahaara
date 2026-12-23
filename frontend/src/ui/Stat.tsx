import type { ReactNode } from "react";

// A number with its label under it, and the row they sit in. All tiles in a row are
// the same size.

export function Stats({ label, children }: { label?: string; children: ReactNode }) {
  return <div className="stats" role={label && "group"} aria-label={label}>{children}</div>;
}

export function Stat({ value, label, tone }: { value: ReactNode; label: string; tone?: "ok" | "bad" }) {
  return (
    <div className={`stat ${tone ?? ""}`.trim()}>
      <b>{value}</b>
      <span>{label}</span>
    </div>
  );
}

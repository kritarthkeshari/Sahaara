import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

// A small coloured label. It always has words, so colour is never the only cue.

export type Tone = "ok" | "warn" | "bad" | "info" | "neutral";

export function Badge({ tone = "neutral", icon: Icon, children }: {
  tone?: Tone; icon?: LucideIcon; children: ReactNode;
}) {
  return (
    <span className={`badge ${tone}`}>
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </span>
  );
}

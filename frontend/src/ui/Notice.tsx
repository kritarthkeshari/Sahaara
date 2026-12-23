import { CircleAlert, CircleCheck, Info, TriangleAlert, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Tone } from "./Badge";

// A message in a tinted box: something to know, or something that went wrong.

const ICONS: Record<Tone, LucideIcon> = {
  neutral: Info, info: Info, ok: CircleCheck, warn: TriangleAlert, bad: CircleAlert,
};

type Props = {
  tone?: Tone;
  role?: "alert" | "status"; // read out by screen readers when it appears
  children: ReactNode;
};

export function Notice({ tone = "neutral", role, children }: Props) {
  const Icon = ICONS[tone];
  return (
    <div className={`notice ${tone}`} role={role}>
      <Icon aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

// What the API or the browser said went wrong. Shows nothing without a message.
export function ErrorNote({ children }: { children: ReactNode }) {
  return children ? <Notice tone="bad" role="alert">{children}</Notice> : null;
}

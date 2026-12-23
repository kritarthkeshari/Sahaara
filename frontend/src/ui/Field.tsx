import type { ReactNode } from "react";

// One form field: the label above, the control under it, and an optional hint. The hint
// is outside the label, so a screen reader reads the label alone.

type Props = { label: string; hint?: ReactNode; wide?: boolean; children: ReactNode };

export function Field({ label, hint, wide, children }: Props) {
  return (
    <div className={wide ? "field wide" : "field"}>
      <label>
        <span>{label}</span>
        {children}
      </label>
      {hint && <small>{hint}</small>}
    </div>
  );
}

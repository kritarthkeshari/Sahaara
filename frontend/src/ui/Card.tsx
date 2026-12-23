import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

// The white box almost everything sits in. Its head is always the same: a dark icon
// tile, the title with an optional line under it, and the actions on the right.

type Props = {
  title?: ReactNode;
  hint?: ReactNode; // one short line under the title
  icon?: LucideIcon;
  actions?: ReactNode;
  className?: string;
  children?: ReactNode;
};

export function Card({ title, hint, icon: Icon, actions, className = "", children }: Props) {
  return (
    <section className={`card ${className}`.trim()}>
      {title && (
        <header className="card-head">
          {Icon && <span className="icon-tile"><Icon aria-hidden="true" /></span>}
          <div className="card-title">
            <h2>{title}</h2>
            {hint && <p>{hint}</p>}
          </div>
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

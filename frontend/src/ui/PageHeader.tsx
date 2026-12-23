import { useEffect, type ReactNode } from "react";

// Names the browser tab after the page that's open.
export function usePageTitle(title: string) {
  useEffect(() => {
    document.title = `${title} · CareBridge`;
  }, [title]);
}

// The top of a page: its title, one line about it, and its main actions.
export function PageHeader({ title, actions, children }: {
  title: string; actions?: ReactNode; children?: ReactNode;
}) {
  usePageTitle(title);
  return (
    <header className="page-head">
      <div>
        <h1>{title}</h1>
        {children && <p>{children}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

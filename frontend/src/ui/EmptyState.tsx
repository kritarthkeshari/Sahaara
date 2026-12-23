import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

type Props = {
  icon: LucideIcon;
  title: string;
  children?: ReactNode; // one or two short sentences
  action?: ReactNode; // a button or link that helps
  isPage?: boolean; // it is the whole page, so its title is the page's heading
};

// What a page or card shows when there's nothing in it, and what to do about it.
export function EmptyState({ icon: Icon, title, children, action, isPage }: Props) {
  const Title = isPage ? "h1" : "b";
  return (
    <div className="empty">
      <span className="empty-icon"><Icon aria-hidden="true" /></span>
      <Title>{title}</Title>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}

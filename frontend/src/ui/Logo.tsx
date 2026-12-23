import { Link } from "react-router";

// The mark is a bridge between two people: two dots with an arch over them.
// frontend/public/favicon.svg is the same drawing.
export function LogoMark() {
  return (
    <svg className="logo-mark" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" />
      <path d="M8 20a8 8 0 0 1 16 0" />
      <circle cx="8" cy="22" r="2.6" />
      <circle cx="24" cy="22" r="2.6" />
    </svg>
  );
}

export function Logo({ to }: { to: string }) {
  return (
    <Link to={to} className="logo">
      <LogoMark />
      CareBridge
    </Link>
  );
}

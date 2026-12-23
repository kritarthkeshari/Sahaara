import { Navigate, useLocation } from "react-router";
import { homeOf, useMe } from "../session";

// Sends a login to the right place: the page it was opening before it had to sign in (if
// that page is one of its own), its only home, or the choice between several.
export default function StartPage() {
  const { roles } = useMe();
  const next = (useLocation().state as { next?: string } | null)?.next;
  const homes = roles.map(homeOf);

  if (next && homes.some((home) => next === home || next.startsWith(`${home}/`))) {
    return <Navigate to={next} replace />;
  }
  if (homes.length === 0) return <Navigate to="/new-family" replace />;
  return <Navigate to={homes.length === 1 ? homes[0] : "/choose"} replace />;
}

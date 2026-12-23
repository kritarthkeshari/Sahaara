import { useState } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import { useSession } from "../session";
import { Button, ErrorNote, Loading, Logo } from "../ui";

// Stands in front of every page that needs a login: sends you to the sign-in page, and
// waits until GET /me has said who you are.
export default function RequireSignIn() {
  const { phone, me, error, reload, signOut } = useSession();
  const { pathname } = useLocation();
  // The address someone opened while signed out is remembered, to go there after signing
  // in. After signing out on purpose it isn't.
  const [cameSignedIn] = useState(phone !== null);

  if (!phone) return <Navigate to="/signin" replace state={cameSignedIn ? null : { next: pathname }} />;
  if (me) return <Outlet />;
  return (
    <main className="solo">
      <Logo to="/" />
      {error ? (
        <div className="card">
          <h1>We couldn&apos;t sign you in</h1>
          <ErrorNote>{error}</ErrorNote>
          <div className="actions">
            <Button variant="primary" onClick={reload}>Try again</Button>
            <Button onClick={signOut}>Use another number</Button>
          </div>
        </div>
      ) : <Loading />}
    </main>
  );
}

import { ChevronRight, HandHeart, HeartPulse, UserRound, type LucideIcon } from "lucide-react";
import { Navigate, useLocation } from "react-router";
import { DEMO_LOGINS, ROLE_TEXT, useSession } from "../session";
import type { RoleName } from "../types";
import { Button, Field, Notice, usePageTitle } from "../ui";

// What each demo login is for.
const DEMO: Record<RoleName, { icon: LucideIcon; text: string }> = {
  earner: { icon: UserRound, text: "Checks prescriptions, answers alerts, sees everything" },
  caregiver: { icon: HandHeart, text: "Marks doses given, records refills" },
  parent: { icon: HeartPulse, text: "One big button per medicine time, and help" },
};

export default function SignInPage() {
  usePageTitle("Sign in");
  const { phone, signIn } = useSession();
  const { state } = useLocation(); // the page someone was opening, for StartPage
  if (phone) return <Navigate to="/start" replace state={state} />;

  return (
    <div className="wrap signin">
      <header className="section-head">
        <h1>Welcome <em>back</em></h1>
        <p>Sign in with your phone number, or look around as the demo family.</p>
      </header>
      <div className="signin-cards">
        <section className="card">
          <h2>Sign in</h2>
          <form className="form-stack" onSubmit={(e) => {
            e.preventDefault();
            const value = String(new FormData(e.currentTarget).get("phone") ?? "").trim();
            if (value) signIn(value);
          }}>
            <Field label="Your phone" hint="With the country code.">
              <input name="phone" type="tel" autoComplete="tel" placeholder="+91…" required />
            </Field>
            <Button type="submit" variant="primary" size="lg">Continue</Button>
          </form>
          <Notice>
            <p className="small">
              This is a login for local development: it asks for no code. Phone OTP (Firebase)
              comes with the deploy.
            </p>
          </Notice>
        </section>

        <section className="card">
          <h2>Try the demo family</h2>
          <p className="muted small">Everyone in it is made up. There is no password.</p>
          <ul className="choices">
            {DEMO_LOGINS.map(({ phone: number, role }) => {
              const { icon: Icon, text } = DEMO[role];
              return (
                <li key={number}>
                  <button type="button" className="choice" onClick={() => signIn(number)}>
                    <span className="icon-tile"><Icon aria-hidden="true" /></span>
                    <span>
                      <b>Demo {ROLE_TEXT[role].toLowerCase()}</b>
                      <small>{text}</small>
                    </span>
                    <ChevronRight aria-hidden="true" />
                  </button>
                </li>
              );
            })}
          </ul>
        </section>
      </div>
    </div>
  );
}

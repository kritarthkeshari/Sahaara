import { ChevronRight, LogOut } from "lucide-react";
import { Link } from "react-router";
import MemberAlarm from "../layouts/MemberAlarm";
import { homeOf, ROLE_TEXT, useMe, useSession } from "../session";
import { Avatar, Button, Logo, usePageTitle } from "../ui";

// For a login with several roles, for example an earner who is a parent in another family.
export default function ChooseRolePage() {
  usePageTitle("Continue as");
  const { roles } = useMe();
  const { signOut } = useSession();
  return (
    <main className="solo">
      <Logo to="/" />
      <section className="card">
        <h1>Continue as</h1>
        <p className="muted">This number has more than one role. You can switch at any time.</p>
        <ul className="choices">
          {roles.map((r) => (
            <li key={`${r.role}-${r.family_id}-${r.parent_id}`}>
              <Link to={homeOf(r)} className="choice">
                <Avatar name={r.parent_name ?? r.family_name} />
                <span>
                  <b>{ROLE_TEXT[r.role]}</b>
                  <small>{r.parent_name ? `${r.parent_name} · ${r.family_name}` : r.family_name}</small>
                </span>
                <ChevronRight aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <div className="actions center">
        <MemberAlarm />
        <Button onClick={signOut} icon={LogOut}>Sign out</Button>
      </div>
    </main>
  );
}

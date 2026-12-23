import { ArrowLeftRight, LogOut } from "lucide-react";
import { ROLE_TEXT, useSession } from "../session";
import type { Role } from "../types";
import { Avatar, Button, ButtonLink } from "../ui";

// Which role is open, and the way out of it: another role of the same login, or signing out.
export default function Account({ role }: { role: Role }) {
  const { me, signOut } = useSession();
  const name = role.parent_name ?? role.family_name;
  return (
    <div className="account">
      <Avatar name={name} size="sm" />
      <div className="account-who">
        <b>{name}</b>
        <span>{ROLE_TEXT[role.role]}</span>
      </div>
      <div className="account-actions">
        {me && me.roles.length > 1 && (
          <ButtonLink to="/choose" size="sm" icon={ArrowLeftRight}>Switch role</ButtonLink>
        )}
        <Button size="sm" icon={LogOut} onClick={signOut}>Sign out</Button>
      </div>
    </div>
  );
}

import { LockKeyhole } from "lucide-react";
import { ButtonLink, EmptyState, Logo, usePageTitle } from "../ui";

// A family or a parent this login doesn't belong to. Like the API, it doesn't say
// whether the address exists.
export default function NotYoursPage() {
  usePageTitle("Not your page");
  return (
    <div className="solo">
      <Logo to="/" /> {/* hidden inside the family's frame, which has its own (app.css) */}
      <EmptyState isPage icon={LockKeyhole} title="This page isn't one of yours"
                  action={<ButtonLink to="/start" variant="primary">Go to my page</ButtonLink>}>
        It may belong to another family, or the address has a mistake in it.
      </EmptyState>
    </div>
  );
}

import { SearchX } from "lucide-react";
import { ButtonLink, EmptyState, usePageTitle } from "../ui";

// Any address that isn't one of the app's pages.
export default function NotFoundPage() {
  usePageTitle("Page not found");
  return (
    <div className="wrap solo">
      <EmptyState isPage icon={SearchX} title="There's no page here"
                  action={<ButtonLink to="/" variant="primary">Go to the start page</ButtonLink>}>
        The address may have a mistake in it, or the page has moved.
      </EmptyState>
    </div>
  );
}

import { ButtonLink } from "../../ui";

// The panel at the end of every public page.
export default function CallToAction() {
  return (
    <section className="wrap">
      <div className="call">
        <h2>See it with a <em>made-up family</em></h2>
        <p>Sign in as the earner, the caregiver or the parent, and look around.</p>
        <ButtonLink to="/signin" variant="primary" size="lg">Try the demo family</ButtonLink>
      </div>
    </section>
  );
}

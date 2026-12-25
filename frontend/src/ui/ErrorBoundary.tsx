import { RotateCw, TriangleAlert } from "lucide-react";
import { Component, type ReactNode } from "react";
import { Bilingual } from "./Bilingual";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";

// When a page has a mistake in it and can't be drawn, React takes everything off the screen.
// This catches the error and says what to do instead. What is around it stays: the menu, the
// SOS alarm and the parent's help button. React offers this only for classes.

type Props = {
  at: string; // the page's address; another page gets a fresh start
  inHindi?: boolean; // for the parent's pages
  children: ReactNode;
};

export class ErrorBoundary extends Component<Props, { failed: boolean }> {
  state = { failed: false };

  // React calls this with the error when something inside couldn't be drawn. It also writes
  // the error to the browser's console.
  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidUpdate(before: Props) {
    if (this.state.failed && before.at !== this.props.at) this.setState({ failed: false });
  }

  render() {
    if (!this.state.failed) return this.props.children;
    const { inHindi } = this.props;
    return (
      <EmptyState
        icon={TriangleAlert}
        title={inHindi ? "यह पेज नहीं खुल पाया · This page couldn't be shown" : "This page couldn't be shown"}
        action={(
          <Button variant="primary" size={inHindi ? "lg" : "md"} icon={RotateCw}
                  onClick={() => window.location.reload()}>
            <Bilingual>{inHindi ? "फिर से खोलें · Load it again" : "Load it again"}</Bilingual>
          </Button>
        )}
      >
        {inHindi
          ? "आपकी जानकारी सुरक्षित है · Something in it went wrong. Your records are safe."
          : "Something in it went wrong. Your records are safe."}
      </EmptyState>
    );
  }
}

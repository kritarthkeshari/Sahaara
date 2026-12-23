import { LifeBuoy } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { doseTime } from "../time";
import { Bilingual, Button, ErrorNote, Notice } from "../ui";

// The parent's help button (SCOPE S12), on every page of theirs. It raises an SOS that
// rings on the family's open pages. No AI is asked.

// Seconds between pressing the button and the alert going out, so a
// mistaken press can be cancelled (false alarms ring everyone's phone).
export const CANCEL_SECONDS = 5;

export default function HelpButton({ parentId }: { parentId: string }) {
  const [countdown, setCountdown] = useState<number | null>(null); // seconds left
  const [sentAt, setSentAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Tick once a second. At the last tick the alert is sent; Cancel stops it.
  useEffect(() => {
    if (countdown === null) return;
    const timer = setTimeout(() => {
      if (countdown > 1) {
        setCountdown(countdown - 1);
        return;
      }
      setCountdown(null);
      api(`/parents/${parentId}/sos`, { method: "POST" })
        .then(() => setSentAt(doseTime(new Date().toISOString())))
        .catch((e) => setError(e instanceof ApiError ? e.detail : "कुछ गड़बड़ हुई · Something went wrong"));
    }, 1000);
    return () => clearTimeout(timer);
  }, [countdown, parentId]);

  if (countdown !== null) {
    return (
      <div className="help counting" role="alert">
        <p>
          <b>{countdown} सेकंड में परिवार को खबर जाएगी</b>
          Asking your family for help in {countdown}…
        </p>
        <Button size="lg" onClick={() => setCountdown(null)}>रद्द करें · Cancel</Button>
      </div>
    );
  }
  return (
    <div className="help">
      <Button variant="danger" size="lg" icon={LifeBuoy}
              onClick={() => { setSentAt(null); setError(null); setCountdown(CANCEL_SECONDS); }}>
        <Bilingual>मदद चाहिए · I need help</Bilingual>
      </Button>
      {sentAt && (
        <Notice tone="ok" role="status">
          <p>
            <b>आपके परिवार को खबर कर दी है ({sentAt})। तकलीफ़ ज़्यादा हो तो 112 पर कॉल करें।</b>{" "}
            Your family has been told. If it gets worse, call 112.
          </p>
        </Notice>
      )}
      <ErrorNote>
        {error && <p>{error} <b>कृपया परिवार को या 112 पर फ़ोन करें · Please call your family or 112.</b></p>}
      </ErrorNote>
    </div>
  );
}

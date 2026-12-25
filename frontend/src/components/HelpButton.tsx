import { LifeBuoy } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError, errorForParent } from "../api";
import { doseTime } from "../time";
import { Bilingual, Button, ErrorNote, Notice } from "../ui";

// The parent's help button (SCOPE S12), on every page of theirs. It raises an SOS that
// rings on the family's open pages. No AI is asked.

// Seconds between pressing the button and the alert going out, so a
// mistaken press can be cancelled (false alarms ring everyone's phone).
export const CANCEL_SECONDS = 5;

// A phone's connection often fails for a moment, so it tries again by itself. If one got
// through without us hearing of it, the next one belongs to the same alarm
// (backend/app/services/sos.py). After the last one the page says to phone instead.
export const TRIES = 3;
const WAIT_SECONDS = 8; // for each answer
export const PAUSE_SECONDS = 2; // before the next try

async function askForHelp(parentId: string): Promise<void> {
  for (let left = TRIES - 1; ; left--) {
    try {
      await api(`/parents/${parentId}/sos`, { method: "POST", seconds: WAIT_SECONDS });
      return;
    } catch (e) {
      const refused = e instanceof ApiError && e.refused; // trying again won't change that
      if (refused || left === 0) throw e;
      await new Promise((resolve) => setTimeout(resolve, PAUSE_SECONDS * 1000));
    }
  }
}

export default function HelpButton({ parentId }: { parentId: string }) {
  const [countdown, setCountdown] = useState<number | null>(null); // seconds left
  const [sending, setSending] = useState(false);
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
      setSending(true);
      askForHelp(parentId)
        .then(() => setSentAt(doseTime(new Date().toISOString())))
        .catch((e) => setError(errorForParent(e)))
        .finally(() => setSending(false));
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
      <Button variant="danger" size="lg" icon={LifeBuoy} disabled={sending}
              onClick={() => { setSentAt(null); setError(null); setCountdown(CANCEL_SECONDS); }}>
        <Bilingual>{sending ? "भेज रहे हैं… · Sending…" : "मदद चाहिए · I need help"}</Bilingual>
      </Button>
      {sending && (
        <Notice tone="warn" role="status">
          <p>
            <b>तकलीफ़ ज़्यादा हो तो रुकिए नहीं, 112 पर कॉल करें।</b>{" "}
            If it&apos;s serious, don&apos;t wait for this: call 112.
          </p>
        </Notice>
      )}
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

import { useEffect, useState } from "react";
import { whenText } from "../time";
import { Notice } from "../ui";

// If the part of CareBridge that sends reminders stops, nobody would notice: a reminder that
// never came looks just like a quiet day. So the family's pages say it. While everything
// works, this shows nothing.

type WorkerHealth = { status: "ok" | "late"; last_round_at: string | null };

export default function RemindersPaused() {
  const [late, setLate] = useState<WorkerHealth | null>(null);

  useEffect(() => {
    let current = true; // an answer that comes after leaving no longer counts
    const check = () => {
      fetch("/api/v1/health/worker")
        .then((res) => res.json())
        .then((worker: WorkerHealth) => { if (current) setLate(worker.status === "late" ? worker : null); })
        .catch(() => {}); // no answer says nothing about the reminders
    };
    check();
    const timer = setInterval(check, 60_000);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, []);

  if (!late) return null;
  return (
    <Notice tone="bad" role="alert">
      <p><b>Reminders have stopped</b></p>
      <p>
        {late.last_round_at
          ? `CareBridge last looked for due reminders at ${whenText(late.last_round_at)}, and not since then.`
          : "CareBridge hasn't started looking for due reminders yet."}{" "}
        Until this message is gone, please check on the medicines yourself.
      </p>
    </Notice>
  );
}

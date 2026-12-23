import { useEffect, useRef, useState } from "react";
import { chime } from "../alarmSound";
import { api } from "../api";
import { ALERTS_CHANGED, POLL_MS } from "../alerts";
import type { Alert, RoleName } from "../types";

// The two numbers in the family menu.

// How many chat messages haven't been opened yet. A new one chimes. While the chat page is
// open (`paused`) this stops: the chat opens the messages and chimes itself.
export function useUnopenedChat(role: RoleName, familyId: string, paused: boolean): number {
  const [count, setCount] = useState(0);
  const last = useRef<number | null>(null); // null until the first check

  useEffect(() => {
    last.current = null;
    setCount(0);
    if (paused) return;
    let current = true; // an answer that comes after leaving no longer counts
    const check = () => {
      api<{ count: number }>(`/chat/unopened?role=${role}&family_id=${familyId}`)
        .then((found) => {
          if (!current) return;
          if (last.current !== null && found.count > last.current) chime();
          last.current = found.count;
          setCount(found.count);
        })
        .catch(() => {}); // a missed check is retried on the next tick
    };
    check();
    const timer = setInterval(check, POLL_MS);
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [role, familyId, paused]);

  return count;
}

// How many alerts nobody has answered yet. Checked once a minute, and at once when an
// alert is answered anywhere in the app.
export function useOpenAlerts(familyId: string): number {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let current = true;
    const check = () => {
      api<Alert[]>(`/families/${familyId}/alerts?only_open=true`)
        .then((open) => { if (current) setCount(open.length); })
        .catch(() => {});
    };
    check();
    const timer = setInterval(check, 60_000);
    window.addEventListener(ALERTS_CHANGED, check);
    return () => {
      current = false;
      clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED, check);
    };
  }, [familyId]);

  return count;
}

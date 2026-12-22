import { useContext, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { TelegramOn } from "../telegram";
import type { TelegramLink } from "../types";

// Shows whether someone has connected Telegram, and if not, their Start link.
// The parent's link is sent to them (any way you like); opening it and tapping
// Start connects their chat, then the bot asks for consent. Shows nothing while
// Telegram is switched off.

type Props = { path: string; who: string; instructions: string };

export default function TelegramConnect({ path, who, instructions }: Props) {
  const telegramOn = useContext(TelegramOn);
  const [link, setLink] = useState<TelegramLink | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!telegramOn) return;
    api<TelegramLink>(path).then(setLink).catch((e: ApiError) => setError(e.detail));
  }, [path, telegramOn]);

  if (!telegramOn) return null;
  if (error) return <p role="alert">Telegram: {error}</p>;
  if (!link) return null;
  if (link.connected) {
    return <p className="connect"><span className="badge ok">Telegram connected</span> {who}</p>;
  }

  async function copy() {
    await navigator.clipboard.writeText(link!.url);
    setCopied(true);
  }

  return (
    <p className="connect">
      <span className="badge warn">Not connected</span> {who}: {instructions}{" "}
      <a href={link.url} target="_blank" rel="noreferrer">{link.url}</a>{" "}
      <button onClick={copy}>{copied ? "Copied" : "Copy link"}</button>
    </p>
  );
}

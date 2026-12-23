import { createContext } from "react";

// Whether CareBridge also uses Telegram (GET /me says so; MESSAGING_BACKEND in .env sets
// it). It's off for now: everything happens in the app's own chat, and no screen mentions
// Telegram. session.tsx fills this in once someone has signed in.
export const TelegramOn = createContext(false);

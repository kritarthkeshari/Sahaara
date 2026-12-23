import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, getDevPhone, setDevPhone } from "./api";
import { TelegramOn } from "./telegram";
import type { Me, Role, RoleName } from "./types";

// Who is signed in, shared by every page. GET /me says which roles a login has, and each
// role has a home of its own (homeOf):
//   earner     /family/...  approves, invites, sees everything, Ops
//   caregiver  /family/...  the same pages without the earner-only actions
//   parent     /parent/...  their own screen: help button, chat, today's medicines
// The pages only decide what to show. The API checks every request again.

// Synthetic demo logins, created by backend/app/services/demo_seed.py.
// No real person has these numbers; tests and the reviewer demo use them.
export const DEMO_LOGINS: { phone: string; role: RoleName }[] = [
  { phone: "+919800000001", role: "earner" },
  { phone: "+919800000003", role: "caregiver" },
  { phone: "+919800000002", role: "parent" },
];

export const ROLE_TEXT: Record<RoleName, string> = {
  earner: "Earner (family owner)",
  caregiver: "Caregiver",
  parent: "Parent",
};

export function homeOf(role: Role): string {
  return role.role === "parent" ? `/parent/${role.parent_id}` : `/family/${role.family_id}`;
}

type Session = {
  phone: string | null; // null: signed out
  me: Me | null; // null until GET /me has answered
  error: string | null;
  signIn: (phone: string) => void;
  signOut: () => void;
  reload: () => Promise<void>; // the roles changed, for example a new family
};

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [phone, setPhone] = useState(getDevPhone);
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    const asked = getDevPhone();
    setError(null);
    try {
      const found = await api<Me>("/me");
      if (getDevPhone() === asked) setMe(found); // not if someone else signed in meanwhile
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Can't reach CareBridge. Check your connection.");
    }
  }, []);

  useEffect(() => {
    if (phone) reload();
  }, [phone, reload]);

  function change(to: string | null) {
    setDevPhone(to);
    setPhone(to);
    setMe(null);
    setError(null);
  }

  const session = { phone, me, error, reload, signIn: change, signOut: () => change(null) };
  return (
    <SessionContext.Provider value={session}>
      <TelegramOn.Provider value={me?.telegram ?? false}>{children}</TelegramOn.Provider>
    </SessionContext.Provider>
  );
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider around it");
  return session;
}

// The signed-in login, for pages behind RequireSignIn, which waits until it's loaded.
export function useMe(): Me {
  const { me } = useSession();
  if (!me) throw new Error("useMe is only for pages behind RequireSignIn");
  return me;
}

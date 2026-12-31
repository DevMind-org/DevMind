import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router";
import { api, ApiError, clearStoredToken, getStoredToken, TOKEN_KEY, type Schemas } from "./client";

type User = Schemas["UserResponse"];
const CurrentUser = createContext<User | null>(null);

export function useCurrentUser() {
  const user = useContext(CurrentUser);
  if (!user) throw new Error("A verified account is required");
  const words = user.email.split("@")[0].split(/[._+-]+/).filter(Boolean);
  const name = words.map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(" ") || user.email;
  const initials = words.slice(0, 2).map(w => w.charAt(0).toUpperCase()).join("") || name[0];
  return { ...user, name, initials };
}

export function AccountProvider({children}: {children: ReactNode}) {
  const [token, setToken] = useState(getStoredToken);
  const [user, setUser] = useState<User | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, retry] = useState(0);
  useEffect(() => {
    if (!token) return;
    let active = true;
    const sync = () => {
      if (token !== getStoredToken()) {
        setUser(null);
        setToken(getStoredToken());
      }
    };
    const onStorage = (e: StorageEvent) => {
      if (e.key === TOKEN_KEY || e.key === null) sync();
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener("devmind:session-ended", sync);
    setFailed(false);
    api().me().then(account => {
      if (active && token === getStoredToken()) setUser(account);
    }).catch(e => {
      if (!active) return;
      if (e instanceof ApiError && e.status === 401) {
        if (token === getStoredToken()) clearStoredToken();
        sync();
      } else setFailed(true);
    });
    return () => {
      active = false;
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("devmind:session-ended", sync);
    };
  }, [token, attempt]);

  if (!token) return <Navigate to="/login" replace />;
  if (failed) return <div role="alert" className="m-8 text-slate-700">
    Could not verify your account.
    <button className="ml-3 text-blue-primary" onClick={() => retry(n => n + 1)}>Retry</button>
  </div>;
  if (!user) return <p role="status" className="m-8 text-slate-600">Checking session…</p>;
  return <CurrentUser.Provider value={user}>{children}</CurrentUser.Provider>;
}

/* Who is signed in. The login token lives in an HttpOnly cookie that scripts
   cannot read; this only keeps the account details to show. */

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

import { api, whenSessionEnds } from "../api.js";
import { resetAssistant } from "../assistant/store.js";
import { toast } from "../components/toast.jsx";

const AuthContext = createContext(null);

/* Text typed on the home page before signing in. */
export const START_TEXT = "cg-start-text";

/* Everything kept in this tab belongs to one account. */
function clearWorkspace({ keepVisitorText = false } = {}) {
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith("cg-") && !(keepVisitorText && key === START_TEXT)) {
      sessionStorage.removeItem(key);
    }
  }
  resetAssistant();
}

export function AuthProvider({ children }) {
  const [state, setState] = useState({ user: null, ready: false, leaving: false });
  const current = useRef(null);

  const apply = useCallback((user, leaving = false) => {
    if (user) {
      const owner = sessionStorage.getItem("cg-owner");
      if (owner !== String(user.id)) {
        clearWorkspace({ keepVisitorText: !owner });
        sessionStorage.setItem("cg-owner", String(user.id));
      }
    } else if (current.current) {
      clearWorkspace();
    }
    current.current = user;
    setState({ user, ready: true, leaving });
  }, []);

  useEffect(() => {
    api.session().then((result) => {
      apply(result.ok ? result.data.user : null);
      if (!result.ok) toast(result.error);
    });
    whenSessionEnds(() => {
      if (!current.current) return;
      apply(null);
      toast("Your session has ended. Please log in again.");
    });
    // Another tab may have logged out or switched accounts.
    const recheck = async () => {
      if (document.visibilityState !== "visible") return;
      const result = await api.session();
      if (result.ok && result.data.user?.id !== current.current?.id) apply(result.data.user);
    };
    document.addEventListener("visibilitychange", recheck);
    return () => document.removeEventListener("visibilitychange", recheck);
  }, [apply]);

  /* After a successful login or sign-up. */
  const refresh = useCallback(async () => {
    const result = await api.session();
    if (!result.ok || !result.data.user) {
      toast("You were not signed in. Check that your browser allows cookies.");
      return false;
    }
    apply(result.data.user);
    return true;
  }, [apply]);

  const signOut = useCallback(async () => {
    const result = await api.logout();
    if (!result.ok) {
      toast(result.error);
      return false;
    }
    apply(null, true);
    toast("You have been logged out.");
    return true;
  }, [apply]);

  const settleLeaving = useCallback(() => {
    setState((value) => (value.leaving ? { ...value, leaving: false } : value));
  }, []);

  return (
    <AuthContext.Provider value={{ ...state, refresh, signOut, settleLeaving, update: apply }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);

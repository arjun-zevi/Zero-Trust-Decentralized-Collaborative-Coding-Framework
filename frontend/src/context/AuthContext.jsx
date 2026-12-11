import { useEffect, useMemo, useState, createContext, useContext } from "react";
import { setAuthToken } from "../services/api";

const STORAGE_KEY = "collab-auth";
const AuthContext = createContext(null);

function getStoredAuth() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return { token: "", user: null };
  }

  try {
    return JSON.parse(raw);
  } catch (_error) {
    return { token: "", user: null };
  }
}

export function AuthProvider({ children }) {
  const initial = getStoredAuth();
  const [token, setToken] = useState(initial.token || "");
  const [user, setUser] = useState(initial.user || null);

  useEffect(() => {
    setAuthToken(token);
  }, [token]);

  const saveAuth = (nextToken, nextUser) => {
    setToken(nextToken);
    setUser(nextUser);
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ token: nextToken, user: nextUser }));
  };

  const logout = () => {
    setToken("");
    setUser(null);
    localStorage.removeItem(STORAGE_KEY);
  };

  const value = useMemo(
    () => ({ token, user, saveAuth, logout }),
    [token, user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, registerUnauthorizedHandler, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const sessionEpochRef = useRef(0);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      sessionEpochRef.current += 1;
      setUser(null);
    });
    let cancelled = false;
    const bootEpoch = sessionEpochRef.current;
    api
      .me()
      .then((res) => {
        if (!cancelled && sessionEpochRef.current === bootEpoch) {
          setUser(res.user);
        }
      })
      .catch(() => {
        if (!cancelled && sessionEpochRef.current === bootEpoch) {
          setStoredToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setAuthLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (emailOrUsername, password) => {
    sessionEpochRef.current += 1;
    const res = await api.login({
      email_or_username: emailOrUsername,
      password,
    });
    setStoredToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(async ({ fullName, username, email, password }) => {
    sessionEpochRef.current += 1;
    const res = await api.register({
      full_name: fullName,
      username,
      email,
      password,
    });
    setStoredToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const demoLogin = useCallback(async () => {
    sessionEpochRef.current += 1;
    const res = await api.demoLogin();
    setStoredToken(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    sessionEpochRef.current += 1;
    try {
      await api.logout();
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, authLoading, login, register, demoLogin, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

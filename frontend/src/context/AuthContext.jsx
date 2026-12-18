import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, getStoredToken, registerUnauthorizedHandler, setStoredToken } from "../api/client";

const AuthContext = createContext(null);

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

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

    const restoreSession = async () => {
      const hasToken = Boolean(getStoredToken());
      const maxAttempts = hasToken ? 3 : 1;

      for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
        try {
          const res = await api.me();
          if (cancelled || sessionEpochRef.current !== bootEpoch) return;
          if (res.token) {
            setStoredToken(res.token, res.remember_me ?? true);
          }
          setUser(res.user);
          return;
        } catch (err) {
          if (cancelled || sessionEpochRef.current !== bootEpoch) return;
          const status = err?.status || 0;
          if (status === 401 || status === 403) {
            // Only clear stored credentials when the server explicitly rejects the session.
            setStoredToken(null);
            setUser(null);
            return;
          }
          // Transient backend restart / network hiccup: keep stored token intact and retry briefly.
          if (attempt < maxAttempts - 1) {
            await sleep(800);
          }
        }
      }
    };

    restoreSession().finally(() => {
      if (!cancelled) setAuthLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (emailOrUsername, password, rememberMe = true) => {
    sessionEpochRef.current += 1;
    const res = await api.login({
      email_or_username: emailOrUsername,
      password,
      remember_me: rememberMe,
    });
    setStoredToken(res.token, res.remember_me ?? rememberMe);
    setUser(res.user);
    return res.user;
  }, []);

  const register = useCallback(
    async ({ fullName, username, email, password, rememberMe = true }) => {
      sessionEpochRef.current += 1;
      const res = await api.register({
        full_name: fullName,
        username,
        email,
        password,
        remember_me: rememberMe,
      });
      setStoredToken(res.token, res.remember_me ?? rememberMe);
      setUser(res.user);
      return res.user;
    },
    []
  );

  const demoLogin = useCallback(async () => {
    sessionEpochRef.current += 1;
    const res = await api.demoLogin();
    setStoredToken(res.token, true);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(async () => {
    sessionEpochRef.current += 1;
    try {
      await api.logout();
    } catch {
      // Clear local session state even if backend is temporarily unreachable.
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

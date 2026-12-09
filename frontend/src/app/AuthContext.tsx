import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { fetchAuthMe, registerProfile } from "../services/authApi";
import { setAccessTokenProvider, type ApiErrorShape } from "../services/apiClient";
import {
  signInWithPassword,
  signOutSession,
  signUpWithPassword,
} from "../services/supabaseAuthApi";
import type { AppRole, AuthMe, RegisterProfileInput } from "../types/auth";

const SESSION_STORAGE_KEY = "gramakart_access_token";

interface AuthContextValue {
  accessToken: string | null;
  user: AuthMe | null;
  loading: boolean;
  error: string | null;
  isAuthenticated: boolean;
  hasRole: (role: AppRole) => boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUpAndRegister: (
    email: string,
    password: string,
    profile: RegisterProfileInput
  ) => Promise<{ needsEmailConfirmation: boolean }>;
  refreshProfile: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(() =>
    sessionStorage.getItem(SESSION_STORAGE_KEY)
  );
  const [user, setUser] = useState<AuthMe | null>(null);
  const [loading, setLoading] = useState<boolean>(Boolean(accessToken));
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setAccessTokenProvider(() => accessToken);
    if (accessToken) {
      sessionStorage.setItem(SESSION_STORAGE_KEY, accessToken);
    } else {
      sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [accessToken]);

  const refreshProfile = useCallback(async () => {
    if (!accessToken) {
      setUser(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const me = await fetchAuthMe();
      setUser(me);
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      if (apiErr.status === 401) {
        setAccessToken(null);
        setUser(null);
      }
      setError(apiErr.message || "Unable to verify session with GramaKart backend.");
    } finally {
      setLoading(false);
    }
  }, [accessToken]);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const signIn = async (email: string, password: string) => {
    setLoading(true);
    setError(null);
    try {
      const session = await signInWithPassword(email, password);
      setAccessTokenProvider(() => session.access_token);
      setAccessToken(session.access_token);
      const me = await fetchAuthMe();
      setUser(me);
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Sign-in failed.");
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const signUpAndRegister = async (
    email: string,
    password: string,
    profile: RegisterProfileInput
  ): Promise<{ needsEmailConfirmation: boolean }> => {
    setLoading(true);
    setError(null);
    try {
      const result = await signUpWithPassword(email, password);
      if (!result.session?.access_token) {
        return { needsEmailConfirmation: true };
      }
      setAccessTokenProvider(() => result.session!.access_token);
      setAccessToken(result.session.access_token);
      const me = await registerProfile(profile);
      setUser(me);
      return { needsEmailConfirmation: false };
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Sign-up failed.");
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const signOut = async () => {
    const token = accessToken;
    setAccessToken(null);
    setUser(null);
    setError(null);
    if (token) {
      try {
        await signOutSession(token);
      } catch {
        // Local session is already cleared.
      }
    }
  };

  const hasRole = useCallback(
    (role: AppRole) => Boolean(user?.roles.includes(role)),
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        user,
        loading,
        error,
        isAuthenticated: Boolean(accessToken && user),
        hasRole,
        signIn,
        signUpAndRegister,
        refreshProfile,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}

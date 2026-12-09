import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { fetchAuthMe, registerProfile } from "../services/authApi";
import { setAccessTokenProvider, type ApiErrorShape } from "../services/apiClient";
import {
  signInWithPassword,
  signOutSession,
  signUpWithPassword,
  type SupabaseUserMetadata,
} from "../services/supabaseAuthApi";
import type { AppRole, AuthMe, RegisterProfileInput } from "../types/auth";

const SESSION_STORAGE_KEY = "gramakart_access_token";
const ALLOWED_LANGUAGES = new Set<RegisterProfileInput["preferred_language"]>(["en", "ta", "hi"]);
const DEFAULT_FALLBACK_NAME = "GramaKart User";

export function sanitizeProfileMetadata(
  metadata?: SupabaseUserMetadata | null,
  email?: string
): RegisterProfileInput {
  const rawName = typeof metadata?.full_name === "string" ? metadata.full_name.trim() : "";
  const emailFallback =
    typeof email === "string" && email.includes("@") ? email.split("@")[0].trim() : "";
  const full_name = (rawName || emailFallback || DEFAULT_FALLBACK_NAME).slice(0, 120);

  const rawLang = metadata?.preferred_language;
  const preferred_language: RegisterProfileInput["preferred_language"] =
    typeof rawLang === "string" &&
    ALLOWED_LANGUAGES.has(rawLang as RegisterProfileInput["preferred_language"])
      ? (rawLang as RegisterProfileInput["preferred_language"])
      : "en";

  return { full_name, preferred_language };
}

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
  const isInitializingProfileRef = useRef(false);

  useEffect(() => {
    setAccessTokenProvider(() => accessToken);
    if (accessToken) {
      sessionStorage.setItem(SESSION_STORAGE_KEY, accessToken);
    } else {
      sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [accessToken]);

  const refreshProfile = useCallback(async () => {
    if (isInitializingProfileRef.current) {
      return;
    }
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
    isInitializingProfileRef.current = true;
    try {
      const session = await signInWithPassword(email, password);
      setAccessTokenProvider(() => session.access_token);
      const profileInput = sanitizeProfileMetadata(session.user?.user_metadata, session.user?.email ?? email);
      await registerProfile(profileInput);
      const me = await fetchAuthMe();
      setAccessToken(session.access_token);
      setUser(me);
    } catch (err) {
      setAccessTokenProvider(() => accessToken);
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Sign-in failed.");
      throw err;
    } finally {
      isInitializingProfileRef.current = false;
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
    isInitializingProfileRef.current = true;
    try {
      const sanitized = sanitizeProfileMetadata(
        {
          full_name: profile.full_name,
          preferred_language: profile.preferred_language,
        },
        email
      );
      const result = await signUpWithPassword(email, password, {
        full_name: sanitized.full_name,
        preferred_language: sanitized.preferred_language,
      });
      if (!result.session?.access_token) {
        return { needsEmailConfirmation: true };
      }
      const sessionToken = result.session.access_token;
      setAccessTokenProvider(() => sessionToken);
      const me = await registerProfile({
        ...sanitized,
        ...(profile.phone ? { phone: profile.phone } : {}),
      });
      setAccessToken(sessionToken);
      setUser(me);
      return { needsEmailConfirmation: false };
    } catch (err) {
      setAccessTokenProvider(() => accessToken);
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Sign-up failed.");
      throw err;
    } finally {
      isInitializingProfileRef.current = false;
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

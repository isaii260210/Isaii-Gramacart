import test from "node:test";
import assert from "node:assert/strict";

const ALLOWED_LANGUAGES = new Set(["en", "ta", "hi"]);
const DEFAULT_FALLBACK_NAME = "GramaKart User";

function sanitizeProfileMetadata(metadata, email) {
  const rawName = typeof metadata?.full_name === "string" ? metadata.full_name.trim() : "";
  const emailFallback =
    typeof email === "string" && email.includes("@") ? email.split("@")[0].trim() : "";
  const full_name = (rawName || emailFallback || DEFAULT_FALLBACK_NAME).slice(0, 120);

  const rawLang = metadata?.preferred_language;
  const preferred_language =
    typeof rawLang === "string" && ALLOWED_LANGUAGES.has(rawLang) ? rawLang : "en";

  return { full_name, preferred_language };
}

function createAuthHarness(deps) {
  let accessToken = null;
  let user = null;
  let loading = false;
  let error = null;
  let isInitializingProfile = false;
  let tokenProvider = () => accessToken;

  const setAccessTokenProvider = (fn) => {
    tokenProvider = fn;
  };

  const refreshProfile = async () => {
    if (isInitializingProfile) return;
    if (!accessToken) {
      user = null;
      loading = false;
      return;
    }
    loading = true;
    error = null;
    try {
      user = await deps.fetchAuthMe();
    } catch (err) {
      if (err?.status === 401) {
        accessToken = null;
        user = null;
      }
      error = err?.message || "Unable to verify session.";
    } finally {
      loading = false;
    }
  };

  const signIn = async (email, password) => {
    loading = true;
    error = null;
    isInitializingProfile = true;
    try {
      const session = await deps.signInWithPassword(email, password);
      setAccessTokenProvider(() => session.access_token);
      const profileInput = sanitizeProfileMetadata(
        session.user?.user_metadata,
        session.user?.email ?? email
      );
      await deps.registerProfile(profileInput);
      const me = await deps.fetchAuthMe();
      accessToken = session.access_token;
      user = me;
    } catch (err) {
      setAccessTokenProvider(() => accessToken);
      error = err?.message || "Sign-in failed.";
      throw err;
    } finally {
      isInitializingProfile = false;
      loading = false;
    }
  };

  const signUpAndRegister = async (email, password, profile) => {
    loading = true;
    error = null;
    isInitializingProfile = true;
    try {
      const sanitized = sanitizeProfileMetadata(
        {
          full_name: profile.full_name,
          preferred_language: profile.preferred_language,
        },
        email
      );
      const result = await deps.signUpWithPassword(email, password, {
        full_name: sanitized.full_name,
        preferred_language: sanitized.preferred_language,
      });
      if (!result.session?.access_token) {
        return { needsEmailConfirmation: true };
      }
      const sessionToken = result.session.access_token;
      setAccessTokenProvider(() => sessionToken);
      const me = await deps.registerProfile({
        ...sanitized,
        ...(profile.phone ? { phone: profile.phone } : {}),
      });
      accessToken = sessionToken;
      user = me;
      return { needsEmailConfirmation: false };
    } catch (err) {
      setAccessTokenProvider(() => accessToken);
      error = err?.message || "Sign-up failed.";
      throw err;
    } finally {
      isInitializingProfile = false;
      loading = false;
    }
  };

  const hasRole = (role) => Boolean(user?.roles.includes(role));

  return {
    getState: () => ({ accessToken, user, loading, error, tokenProviderValue: tokenProvider() }),
    signIn,
    signUpAndRegister,
    refreshProfile,
    hasRole,
  };
}

const baseUser = {
  id: "u1",
  full_name: "Asha",
  email: "asha@example.com",
  phone: null,
  preferred_language: "ta",
  is_active: true,
  roles: ["customer"],
  seller: null,
  assigned_warehouse_ids: [],
};

test("1. Existing account with initialized profile signs in", async () => {
  const calls = [];
  const auth = createAuthHarness({
    signInWithPassword: async () => {
      calls.push("signInWithPassword");
      return {
        access_token: "tok-1",
        user: { id: "u1", email: "asha@example.com", user_metadata: { full_name: "Asha", preferred_language: "ta" } },
      };
    },
    signUpWithPassword: async () => ({}),
    registerProfile: async () => {
      calls.push("registerProfile");
      return baseUser;
    },
    fetchAuthMe: async () => {
      calls.push("fetchAuthMe");
      return baseUser;
    },
  });

  await auth.signIn("asha@example.com", "secret");
  assert.deepEqual(calls, ["signInWithPassword", "registerProfile", "fetchAuthMe"]);
  assert.equal(auth.getState().accessToken, "tok-1");
  assert.equal(auth.getState().user?.id, "u1");
  assert.equal(auth.getState().loading, false);
});

test("2. Existing account without profile signs in and initializes profile before fetchAuthMe", async () => {
  const calls = [];
  let tokenAtRegister = null;
  const auth = createAuthHarness({
    signInWithPassword: async () => {
      calls.push("signInWithPassword");
      return {
        access_token: "tok-2",
        user: { id: "u2", email: "new@example.com", user_metadata: { full_name: "New User", preferred_language: "hi" } },
      };
    },
    signUpWithPassword: async () => ({}),
    registerProfile: async (payload) => {
      calls.push(`registerProfile:${payload.full_name}:${payload.preferred_language}`);
      tokenAtRegister = auth.getState().tokenProviderValue;
      assert.equal(auth.getState().accessToken, null);
      return { ...baseUser, id: "u2", full_name: payload.full_name, preferred_language: payload.preferred_language };
    },
    fetchAuthMe: async () => {
      calls.push("fetchAuthMe");
      return { ...baseUser, id: "u2", full_name: "New User", preferred_language: "hi" };
    },
  });

  await auth.signIn("new@example.com", "secret");
  assert.equal(tokenAtRegister, "tok-2");
  assert.deepEqual(calls, ["signInWithPassword", "registerProfile:New User:hi", "fetchAuthMe"]);
  assert.equal(auth.getState().accessToken, "tok-2");
});

test("3. Signup with email confirmation enabled returns needsEmailConfirmation without committing token", async () => {
  let registerCalled = false;
  let capturedMeta = null;
  const auth = createAuthHarness({
    signInWithPassword: async () => ({ access_token: "", user: { id: "" } }),
    signUpWithPassword: async (_e, _p, meta) => {
      capturedMeta = meta;
      return { user: { id: "u3", email: "confirm@example.com" }, session: null };
    },
    registerProfile: async () => {
      registerCalled = true;
      return baseUser;
    },
    fetchAuthMe: async () => baseUser,
  });

  const res = await auth.signUpAndRegister("confirm@example.com", "secret", {
    full_name: "Confirm User",
    preferred_language: "ta",
  });
  assert.equal(res.needsEmailConfirmation, true);
  assert.equal(registerCalled, false);
  assert.equal(auth.getState().accessToken, null);
  assert.deepEqual(capturedMeta, { full_name: "Confirm User", preferred_language: "ta" });
});

test("4. Signup with immediate session registers profile before committing token", async () => {
  const auth = createAuthHarness({
    signInWithPassword: async () => ({ access_token: "", user: { id: "" } }),
    signUpWithPassword: async () => ({
      user: { id: "u4", email: "imm@example.com" },
      session: { access_token: "tok-4", user: { id: "u4", email: "imm@example.com" } },
    }),
    registerProfile: async (payload) => {
      assert.equal(auth.getState().accessToken, null);
      assert.equal(auth.getState().tokenProviderValue, "tok-4");
      return { ...baseUser, id: "u4", full_name: payload.full_name };
    },
    fetchAuthMe: async () => baseUser,
  });

  const res = await auth.signUpAndRegister("imm@example.com", "secret", {
    full_name: "Immediate User",
    preferred_language: "en",
  });
  assert.equal(res.needsEmailConfirmation, false);
  assert.equal(auth.getState().accessToken, "tok-4");
  assert.equal(auth.getState().user?.full_name, "Immediate User");
});

test("5. Missing or invalid signup metadata uses safe fallbacks", () => {
  const fromInvalid = sanitizeProfileMetadata(
    { full_name: "   ", preferred_language: "fr" },
    "ravi@example.com"
  );
  assert.deepEqual(fromInvalid, { full_name: "ravi", preferred_language: "en" });

  const fromMissingAll = sanitizeProfileMetadata(undefined, undefined);
  assert.deepEqual(fromMissingAll, { full_name: "GramaKart User", preferred_language: "en" });
});

test("6. Profile initialization failure cleans up and does not commit token", async () => {
  const auth = createAuthHarness({
    signInWithPassword: async () => ({
      access_token: "tok-fail",
      user: { id: "u5", email: "fail@example.com" },
    }),
    signUpWithPassword: async () => ({}),
    registerProfile: async () => {
      throw { status: 500, message: "Backend error" };
    },
    fetchAuthMe: async () => baseUser,
  });

  await assert.rejects(() => auth.signIn("fail@example.com", "secret"));
  assert.equal(auth.getState().accessToken, null);
  assert.equal(auth.getState().tokenProviderValue, null);
  assert.equal(auth.getState().loading, false);
  assert.equal(auth.getState().error, "Backend error");
});

test("7. No accidental role escalation", async () => {
  const auth = createAuthHarness({
    signInWithPassword: async () => ({
      access_token: "tok-7",
      user: { id: "u7", email: "cust@example.com" },
    }),
    signUpWithPassword: async () => ({}),
    registerProfile: async () => baseUser,
    fetchAuthMe: async () => baseUser,
  });

  await auth.signIn("cust@example.com", "secret");
  assert.equal(auth.hasRole("customer"), true);
  assert.equal(auth.hasRole("admin"), false);
  assert.equal(auth.hasRole("seller"), false);
  assert.equal(auth.hasRole("warehouse_staff"), false);
});

import { createClient } from "@supabase/supabase-js";

const rawUrl = import.meta.env.VITE_SUPABASE_URL;
const rawAnonKey =
  import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ||
  import.meta.env.VITE_SUPABASE_ANON_KEY;

const OAUTH_INTENT_KEY = "cdss_oauth_intent";
const OAUTH_ACTIVATION_TOKEN_KEY = "cdss_oauth_activation_token";

const isValidHttpUrl = (str) => {
  if (!str || typeof str !== "string") return false;
  try {
    const parsed = new URL(str);
    return (parsed.protocol === "http:" || parsed.protocol === "https:") && !str.includes("placeholder");
  } catch {
    return false;
  }
};

export const isSupabaseConfigured = Boolean(
  isValidHttpUrl(rawUrl) &&
    rawAnonKey &&
    typeof rawAnonKey === "string" &&
    rawAnonKey.trim().length > 10 &&
    !rawAnonKey.includes("placeholder")
);

const unconfiguredAuthHandler = {
  getSession: async () => ({ data: { session: null }, error: null }),
  exchangeCodeForSession: async () => ({
    data: { session: null },
    error: { message: "Supabase authentication is not configured." },
  }),
  signInWithOAuth: async () => ({
    data: null,
    error: { message: "Supabase Google OAuth is not configured in this environment." },
  }),
  onAuthStateChange: () => ({
    data: { subscription: { unsubscribe: () => {} } },
  }),
  signInWithPassword: async () => ({
    data: null,
    error: {
      message:
        "Supabase cloud authentication is not configured. Please set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in your environment.",
    },
  }),
  signUp: async () => ({
    data: null,
    error: {
      message:
        "Supabase cloud registration is not configured. Please set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in your environment.",
    },
  }),
  signOut: async () => ({ error: null }),
  getUser: async () => ({ data: { user: null }, error: null }),
  resend: async () => ({
    data: null,
    error: {
      message: "Email verification is unavailable because Supabase is not configured.",
    },
  }),
  resetPasswordForEmail: async () => ({
    data: null,
    error: {
      message: "Password reset is unavailable because Supabase is not configured.",
    },
  }),
  updateUser: async () => ({
    data: null,
    error: {
      message: "User profile updates are unavailable because Supabase is not configured.",
    },
  }),
};

if (!isSupabaseConfigured) {
  console.warn(
    "[Supabase] VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY are not configured. Cloud authentication is disabled; running in local demo mode without speculative network fallbacks."
  );
}

export const supabase = isSupabaseConfigured
  ? createClient(rawUrl, rawAnonKey, {
      auth: {
        flowType: "pkce",
        detectSessionInUrl: true,
        persistSession: true,
        autoRefreshToken: true,
      },
    })
  : { auth: unconfiguredAuthHandler };

export function clearOAuthIntent() {
  try {
    sessionStorage.removeItem(OAUTH_INTENT_KEY);
    sessionStorage.removeItem(OAUTH_ACTIVATION_TOKEN_KEY);
  } catch (_) {}
}

export function consumeOAuthIntent() {
  try {
    const rawIntent = sessionStorage.getItem(OAUTH_INTENT_KEY);
    const activationToken = sessionStorage.getItem(OAUTH_ACTIVATION_TOKEN_KEY);
    clearOAuthIntent();
    if (!rawIntent) {
      return { mode: "login", activationToken: null };
    }
    const parsed = JSON.parse(rawIntent);
    const ageMs = Date.now() - Number(parsed.createdAt || 0);
    if (!Number.isFinite(ageMs) || ageMs > 15 * 60 * 1000) {
      return { mode: "login", activationToken: null };
    }
    return {
      mode: parsed.mode || "login",
      activationToken: activationToken || null,
    };
  } catch {
    clearOAuthIntent();
    return { mode: "login", activationToken: null };
  }
}

export async function startGoogleOAuth({ mode = "login", activationToken = null } = {}) {
  if (!isSupabaseConfigured) {
    return { error: { message: "Google sign-in is not configured in this environment." } };
  }

  try {
    clearOAuthIntent();
    sessionStorage.setItem(
      OAUTH_INTENT_KEY,
      JSON.stringify({ mode, createdAt: Date.now() })
    );
    if (mode === "activate") {
      if (!activationToken || !activationToken.trim()) {
        clearOAuthIntent();
        return { error: { message: "Activation invitation token is required." } };
      }
      // Keep raw activation token strictly in sessionStorage; never append it to OAuth redirectTo.
      sessionStorage.setItem(OAUTH_ACTIVATION_TOKEN_KEY, activationToken.trim());
    }

    const redirectTo = `${window.location.origin}/auth/callback`;
    const { data, error } = await supabase.auth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo,
      },
    });
    if (error) {
      clearOAuthIntent();
    }
    return { data, error };
  } catch (err) {
    clearOAuthIntent();
    return { data: null, error: { message: err?.message || "Failed to initiate Google sign-in." } };
  }
}

export default supabase;

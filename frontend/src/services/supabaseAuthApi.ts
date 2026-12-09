import axios from "axios";

const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL ?? "").trim().replace(/\/+$/, "");
const publishableKey = (import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY ?? "").trim();

export interface SupabaseSession {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: {
    id: string;
    email?: string;
  };
}

function getAuthHeaders() {
  if (!supabaseUrl || !publishableKey) {
    throw new Error("Supabase URL or Publishable key is not configured in frontend/.env.");
  }
  return {
    apikey: publishableKey,
    "Content-Type": "application/json",
  };
}

export async function signInWithPassword(
  email: string,
  password: string
): Promise<SupabaseSession> {
  const { data } = await axios.post<SupabaseSession>(
    `${supabaseUrl}/auth/v1/token?grant_type=password`,
    { email, password },
    { headers: getAuthHeaders(), timeout: 15000 }
  );
  return data;
}

export async function signUpWithPassword(
  email: string,
  password: string
): Promise<{ user?: { id: string; email?: string }; session?: SupabaseSession | null }> {
  const { data } = await axios.post(
    `${supabaseUrl}/auth/v1/signup`,
    { email, password },
    { headers: getAuthHeaders(), timeout: 15000 }
  );
  return data;
}

export async function signOutSession(accessToken: string): Promise<void> {
  if (!supabaseUrl || !publishableKey) return;
  await axios.post(
    `${supabaseUrl}/auth/v1/logout`,
    {},
    {
      headers: {
        ...getAuthHeaders(),
        Authorization: `Bearer ${accessToken}`,
      },
      timeout: 10000,
    }
  );
}

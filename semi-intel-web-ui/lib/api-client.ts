import { auth } from "@/lib/auth";

const BACKEND_URL = process.env.BACKEND_URL || "http://localhost:8000";

export async function fetchFromAPI(endpoint: string, options: RequestInit = {}) {
  const session = await auth();
  
  if (!session) {
    throw new Error("Unauthorized: No active session");
  }

  // Inject Headers for Backend to identify user (Zero Trust)
  const headers = {
    "Content-Type": "application/json",
    "X-User-ID": session.user.email || "unknown",
    "X-User-Role": session.user.role || "analyst",
    ...options.headers,
  };

  const res = await fetch(`${BACKEND_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || "API Request Failed");
  }

  return res.json();
}
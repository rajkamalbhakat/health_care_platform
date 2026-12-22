// Small helper for talking to the backend.
// Every request sends the login token, and every error becomes a readable message.

const TOKEN_KEY = "gramcare_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY));

export class ApiError extends Error {
  constructor(message, status, problems = []) {
    super(message);
    this.status = status;
    this.problems = problems; // e.g. prescription rule problems
  }
}

/**
 * api("/api/cases")                      -> GET
 * api("/api/cases", { method: "POST", body: {...} })   -> JSON body
 * api("/api/cases", { method: "POST", form: formData }) -> file upload
 */
export async function api(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";

  const res = await fetch(path, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) });
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    // FastAPI puts the error in "detail": a string, a list (validation) or an object (our rule problems).
    const detail = data?.detail;
    if (typeof detail === "string") throw new ApiError(detail, res.status);
    if (detail?.error) throw new ApiError(detail.error, res.status, detail.problems || []);
    if (Array.isArray(detail)) throw new ApiError(detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join(", "), res.status);
    throw new ApiError("Something went wrong. Please try again.", res.status);
  }
  // The free server sleeps when nobody uses it, and answers with a web page while it wakes up.
  if (data === null) throw new ApiError("The server is starting. Please try again in a minute.", 503);
  return data;
}

// Dates come from the server in UTC; show them in the user's local time.
export const fmtDate = (iso) =>
  iso ? new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : "";
export const fmtDay = (iso) => (iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" }) : "");

// Move to another page, e.g. go("/case/12")
export const go = (path) => (window.location.hash = path);

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:5000/api";

const TOKEN_STORAGE_KEY = "ai_lms_access_token";
const USER_STORAGE_KEY = "ai_lms_user";

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function getStoredUser() {
  const raw = localStorage.getItem(USER_STORAGE_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveAuthSession(token, user) {
  localStorage.setItem(TOKEN_STORAGE_KEY, token);
  localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
}

export function clearAuthSession() {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
  localStorage.removeItem(USER_STORAGE_KEY);
}

export async function apiRequest(
  path,
  { method = "GET", body = null, headers = {}, auth = true } = {}
) {
  const requestHeaders = { ...headers };
  const isFormData = body instanceof FormData;

  if (body !== null && !isFormData && !requestHeaders["Content-Type"]) {
    requestHeaders["Content-Type"] = "application/json";
  }

  if (auth) {
    const token = getStoredToken();
    if (token) {
      requestHeaders["Authorization"] = `Bearer ${token}`;
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers: requestHeaders,
    body: body === null ? null : isFormData ? body : JSON.stringify(body),
  });

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    data = await response.json();
  }

  if (response.status === 401 && auth) {
    clearAuthSession();
    if (unauthorizedHandler) {
      unauthorizedHandler(
        data?.error || "Your session has expired. Please log in again."
      );
    }
    throw new Error(data?.error || "Authentication required.");
  }

  if (!response.ok) {
    throw new Error(
      data?.error || data?.message || `Request failed (${response.status})`
    );
  }

  return data;
}

export async function apiFetchBlob(path) {
  const token = getStoredToken();
  const headers = token ? { Authorization: `Bearer ${token}` } : {};

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    headers,
  });

  if (response.status === 401) {
    clearAuthSession();
    let msg = "Your session has expired. Please log in again.";
    try {
      const errData = await response.json();
      msg = errData?.error || msg;
    } catch {
      // ignore non-JSON body
    }
    if (unauthorizedHandler) {
      unauthorizedHandler(msg);
    }
    throw new Error(msg);
  }

  if (!response.ok) {
    let msg = `Download failed (${response.status})`;
    try {
      const errData = await response.json();
      msg = errData?.error || errData?.message || msg;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(msg);
  }

  return response.blob();
}

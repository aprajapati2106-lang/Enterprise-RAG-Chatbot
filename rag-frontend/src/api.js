const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const ACCESS_KEY = "access_token";
const REFRESH_KEY = "refresh_token";

export const tokens = {
  get access() {
    return localStorage.getItem(ACCESS_KEY);
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY);
  },
  set(data) {
    localStorage.setItem(ACCESS_KEY, data.access_token);
    localStorage.setItem(REFRESH_KEY, data.refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY);
    localStorage.removeItem(REFRESH_KEY);
  },
};

// Refresh token ek j vaar vapray, etle ek sathe ek j refresh chalavvo
let refreshPromise = null;

async function refreshTokens() {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const refresh = tokens.refresh;
      if (!refresh) throw new Error("No refresh token");
      const res = await fetch(`${API_URL}/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!res.ok) {
        tokens.clear();
        throw new Error("Session expired");
      }
      tokens.set(await res.json());
    })().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

function parseError(data, status) {
  const detail = data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((e) => `${(e.loc || []).slice(1).join(".")}: ${e.msg}`).join(", ");
  }
  return `Error ${status}`;
}

async function request(path, { method = "GET", body, formData, auth = true } = {}, retry = true) {
  const headers = {};
  if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`;

  let payload;
  if (formData) {
    payload = formData;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let res;
  try {
    res = await fetch(`${API_URL}${path}`, { method, headers, body: payload });
  } catch {
    throw new Error("Backend sathe connect nathi thatu. Server chalu che?");
  }

  // Access token expire thay to navo lai ne ek vaar pharithi try karo
  if (res.status === 401 && auth && retry && tokens.refresh) {
    try {
      await refreshTokens();
    } catch {
      window.dispatchEvent(new Event("auth:logout"));
      throw new Error("Session expire thai gayu, pharithi login karo");
    }
    return request(path, { method, body, formData, auth }, false);
  }

  const data = await res.json().catch(() => null);

  if (!res.ok) {
    if (res.status === 401 && auth) window.dispatchEvent(new Event("auth:logout"));
    throw new Error(parseError(data, res.status));
  }
  return data;
}

export const api = {
  register: (data) => request("/register", { method: "POST", body: data, auth: false }),
  login: (username, password) =>
    request("/login", { method: "POST", body: { username, password }, auth: false }),
  logout: (refresh_token) =>
    request("/logout", { method: "POST", body: { refresh_token }, auth: false }),
  me: () => request("/me"),

  documents: () => request("/documents"),
  uploadDocument: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/documents/upload", { method: "POST", formData: fd });
  },
  reprocessDocument: (id) => request(`/documents/${id}/reprocess`, { method: "POST" }),
  deleteDocument: (id) => request(`/documents/${id}`, { method: "DELETE" }),

  ask: (query, chatId, documentId) => {
    const params = new URLSearchParams({ query });
    if (chatId) params.set("chat_id", chatId);
    if (documentId) params.set("document_id", documentId);
    return request(`/chats/ask?${params}`, { method: "POST" });
  },
  chats: () => request("/chats/history"),
  chat: (id) => request(`/chats/history/${id}`),
  deleteChat: (id) => request(`/chats/history/${id}`, { method: "DELETE" }),
};
import { createContext, useContext, useEffect, useState } from "react";
import { api, tokens } from "./api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(() => Boolean(tokens.access));

  // api.js ne session khatam thay to user ne logout karo
  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener("auth:logout", onLogout);
    return () => window.removeEventListener("auth:logout", onLogout);
  }, []);

  // Page reload thay tyare token hoy to user ni mahiti pharithi lavo
  useEffect(() => {
    if (!tokens.access) return;
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function login(username, password) {
    const data = await api.login(username, password);
    tokens.set(data);
    setUser(await api.me());
  }

  async function register(form) {
    await api.register(form);
    await login(form.username, form.password);
  }

  async function logout() {
    try {
      if (tokens.refresh) await api.logout(tokens.refresh);
    } catch {
      // logout fail thay to pan local session kadhi nakho
    }
    tokens.clear();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { api, getToken, setToken } from "./api";
import type { User } from "./types";

interface Ctx { user: User | null; loading: boolean; login(u: string, p: string): Promise<User>; register(u: string, p: string, name: string): Promise<User>; logout(): void; refresh(): Promise<void>; }
const C = createContext<Ctx>(null as any);
export const useAuth = () => useContext(C);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(!!getToken());
  const refresh = async () => { try { setUser(await api("/auth/me")); } catch { setToken(null); setUser(null); } };
  useEffect(() => { if (getToken()) refresh().finally(() => setLoading(false)); }, []);
  const done = (r: any) => { setToken(r.token); setUser(r.user); return r.user as User; };
  return <C.Provider value={{ user, loading, refresh,
    login: async (username, password) => done(await api("/auth/login", "POST", { username, password })),
    register: async (username, password, full_name) => done(await api("/auth/register", "POST", { username, password, full_name })),
    logout: () => { setToken(null); setUser(null); } }}>{children}</C.Provider>;
}

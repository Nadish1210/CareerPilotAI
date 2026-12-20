import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useEffect, useState } from "react";
import { LayoutDashboard, UserRound, FilePlus2, Files, Upload, Bot, History, LineChart, Settings, Users, Sparkles, Megaphone, SlidersHorizontal, LogOut, Menu, X, Activity } from "lucide-react";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import { AuthImg } from "./ui";

const userNav = [
  ["/app", "Overview", LayoutDashboard], ["/app/profile", "My profile", UserRound], ["/app/cv/new", "Create CV", FilePlus2],
  ["/app/cvs", "My CVs", Files], ["/app/import", "Import CV", Upload], ["/app/assistant", "Career assistant", Bot],
  ["/app/history", "Chat history", History], ["/app/analysis", "Career analysis", LineChart], ["/app/settings", "Account settings", Settings],
] as const;
const adminNav = [
  ["/admin", "Overview", Activity], ["/admin/users", "Users", Users], ["/admin/ai", "AI settings", Sparkles],
  ["/admin/announcements", "Announcements", Megaphone], ["/admin/site", "Site & templates", SlidersHorizontal], ["/app/settings", "My account", Settings],
] as const;

export function Footer({ text }: { text?: string }) {
  return <footer className="py-6 text-center text-xs text-slate-500">{text || "Developed by Nadish"}</footer>;
}

export default function Layout({ admin }: { admin?: boolean }) {
  const { user, logout } = useAuth(); const nav = useNavigate();
  const [open, setOpen] = useState(false); const [footer, setFooter] = useState("Developed by Nadish");
  const [logo, setLogo] = useState(false);
  useEffect(() => { api("/public/settings").then(s => { setFooter(s.footer_text); setLogo(s.has_business_logo); }).catch(() => {}); }, []);
  const items = admin ? adminNav : userNav;
  const side = <nav className="flex h-full flex-col p-4">
    <div className="mb-6 flex items-center gap-3 px-2"><img src="/logo.png" alt="CareerPilot AI" className="h-10 w-10 rounded-xl" /><span className="font-extrabold text-white">CareerPilot <span className="text-emerald-400">AI</span></span></div>
    <div className="flex-1 space-y-1 overflow-y-auto">
      {items.map(([to, label, Icon]) => <NavLink key={to + label} to={to} end={to === "/app" || to === "/admin"} onClick={() => setOpen(false)}
        className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${isActive ? "bg-emerald-500/15 text-emerald-300" : "text-slate-400 hover:bg-navy-700 hover:text-white"}`}>
        <Icon className="h-4 w-4" />{label}</NavLink>)}
      {user?.role === "admin" && <NavLink to={admin ? "/app" : "/admin"} className="mt-4 flex items-center gap-3 rounded-lg border border-teal-500/30 px-3 py-2.5 text-sm text-teal-300 hover:bg-teal-500/10">{admin ? "Switch to user area" : "Open admin console"}</NavLink>}
    </div>
    <div className="mt-4 flex items-center gap-3 border-t border-navy-700 pt-4">
      <AuthImg path={user?.avatar_path ? `/files/avatars/${user.id}/avatar` : null} className="h-9 w-9 rounded-full object-cover"
        fallback={<div className="flex h-9 w-9 items-center justify-center rounded-full bg-teal-500/20 text-sm font-bold text-teal-300">{user?.username[0].toUpperCase()}</div>} />
      <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-white">{user?.full_name || user?.username}</p><p className="text-xs text-slate-500">{user?.role}</p></div>
      <button aria-label="Log out" className="rounded-lg p-2 text-slate-400 hover:bg-navy-700 hover:text-white" onClick={() => { logout(); nav("/login"); }}><LogOut className="h-4 w-4" /></button>
    </div></nav>;
  return <div className="min-h-screen lg:flex">
    <aside className="hidden w-64 shrink-0 border-r border-navy-700 bg-navy-950 lg:block"><div className="sticky top-0 h-screen">{side}</div></aside>
    <div className="sticky top-0 z-30 flex items-center justify-between border-b border-navy-700 bg-navy-950 px-4 py-3 lg:hidden">
      <img src="/logo.png" alt="CareerPilot AI" className="h-8 w-8 rounded-lg" />
      <button aria-label="Menu" onClick={() => setOpen(!open)} className="rounded-lg p-2 hover:bg-navy-700">{open ? <X /> : <Menu />}</button></div>
    {open && <div className="fixed inset-0 z-20 bg-navy-950 pt-14 lg:hidden">{side}</div>}
    <main className="min-w-0 flex-1"><div className="mx-auto max-w-6xl p-4 sm:p-8"><Outlet /></div><Footer text={footer} /></main>
  </div>;
}

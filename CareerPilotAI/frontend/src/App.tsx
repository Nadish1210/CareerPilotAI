import { Navigate, Route, Routes } from "react-router-dom";
import { ReactNode } from "react";
import { useAuth } from "./lib/auth";
import { Spinner } from "./components/ui";
import Layout from "./components/Layout";
import { Login, Register, Forgot, ResetPassword } from "./pages/AuthPages";
import { Overview, Profile, AccountSettings } from "./pages/UserPages";
import CVBuilder from "./pages/CVBuilder";
import { MyCVs, ImportCV } from "./pages/CVPages";
import { Assistant, ChatHistory, Analysis } from "./pages/AssistantPages";
import { AdminHome, AdminUsers, AdminAI, AdminAnnouncements, AdminSite } from "./pages/AdminPages";

function Guard({ children, admin }: { children: ReactNode; admin?: boolean }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="flex h-screen items-center justify-center"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace />;
  if (admin && user.role !== "admin") return <Navigate to="/app" replace />;
  return <>{children}</>;
}
function Home() { const { user, loading } = useAuth(); if (loading) return null; return <Navigate to={user ? (user.role === "admin" ? "/admin" : "/app") : "/login"} replace />; }

export default function App() {
  return <Routes>
    <Route path="/" element={<Home />} />
    <Route path="/login" element={<Login />} /><Route path="/register" element={<Register />} />
    <Route path="/forgot-password" element={<Forgot />} /><Route path="/reset-password" element={<ResetPassword />} />
    <Route path="/app" element={<Guard><Layout /></Guard>}>
      <Route index element={<Overview />} /><Route path="profile" element={<Profile />} />
      <Route path="cv/new" element={<CVBuilder />} /><Route path="cv/:id" element={<CVBuilder />} />
      <Route path="cvs" element={<MyCVs />} /><Route path="import" element={<ImportCV />} />
      <Route path="assistant" element={<Assistant />} /><Route path="assistant/:id" element={<Assistant />} />
      <Route path="history" element={<ChatHistory />} /><Route path="analysis" element={<Analysis />} />
      <Route path="settings" element={<AccountSettings />} />
    </Route>
    <Route path="/admin" element={<Guard admin><Layout admin /></Guard>}>
      <Route index element={<AdminHome />} /><Route path="users" element={<AdminUsers />} />
      <Route path="ai" element={<AdminAI />} /><Route path="announcements" element={<AdminAnnouncements />} />
      <Route path="site" element={<AdminSite />} />
    </Route>
    <Route path="*" element={<Home />} />
  </Routes>;
}

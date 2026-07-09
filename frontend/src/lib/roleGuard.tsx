import { Navigate, Outlet } from "react-router-dom";

import { useAuth } from "./auth-context";
import type { UserRole } from "./types";

export function RoleGuard({ allowedRoles }: { allowedRoles: UserRole[] }) {
  const { user, loading } = useAuth();

  if (loading) return <div className="p-8 text-center text-slate-500">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (!allowedRoles.includes(user.role)) return <Navigate to="/" replace />;

  return <Outlet />;
}

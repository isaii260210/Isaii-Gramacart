import type { ReactNode } from "react";
import { Navigate, Link, useLocation } from "react-router-dom";
import { Loader2, ShieldAlert } from "lucide-react";
import { useAuth } from "../app/AuthContext";
import type { AppRole } from "../types/auth";

interface ProtectedRouteProps {
  allowedRoles: AppRole[];
  children: ReactNode;
}

export function ProtectedRoute({ allowedRoles, children }: ProtectedRouteProps) {
  const { isAuthenticated, loading, user } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <div className="flex items-center gap-2 text-sm text-slate-600">
          <Loader2 className="h-4 w-4 animate-spin text-emerald-700" />
          Verifying session and permissions...
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  const permitted = allowedRoles.some((role) => user.roles.includes(role));
  if (!permitted) {
    return (
      <div className="mx-auto max-w-lg rounded-xl border border-rose-200 bg-white p-6 text-center shadow-xs">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-rose-50 text-rose-600">
          <ShieldAlert className="h-6 w-6" />
        </div>
        <h2 className="mt-4 text-lg font-semibold text-slate-900">
          Access Restricted (403)
        </h2>
        <p className="mt-2 text-sm text-slate-600">
          Your account ({user.email}) currently holds roles:{" "}
          <span className="font-medium text-slate-800">{user.roles.join(", ")}</span>. This
          workspace requires one of: <span className="font-medium">{allowedRoles.join(", ")}</span>.
        </p>
        <Link
          to="/"
          className="mt-5 inline-flex items-center rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
        >
          Return to Storefront
        </Link>
      </div>
    );
  }

  return <>{children}</>;
}

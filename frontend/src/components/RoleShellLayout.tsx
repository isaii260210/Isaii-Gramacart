import { useState, type ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import {
  LogIn,
  LogOut,
  Menu,
  ShieldCheck,
  ShoppingBag,
  Sprout,
  Store,
  Warehouse,
  X,
  type LucideIcon,
} from "lucide-react";
import { useAuth } from "../app/AuthContext";
import type { AppRole } from "../types/auth";

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

interface RoleShellLayoutProps {
  portalTitle: string;
  portalSubtitle: string;
  accentBgClass: string;
  navItems: NavItem[];
  children: ReactNode;
}

const PORTAL_SWITCH_LINKS: Array<{
  role: AppRole;
  label: string;
  to: string;
  icon: LucideIcon;
}> = [
  { role: "customer", label: "Storefront", to: "/", icon: ShoppingBag },
  { role: "seller", label: "Seller ERP", to: "/seller", icon: Store },
  { role: "warehouse_staff", label: "Warehouse", to: "/warehouse", icon: Warehouse },
  { role: "admin", label: "Admin", to: "/admin", icon: ShieldCheck },
];

export function RoleShellLayout({
  portalTitle,
  portalSubtitle,
  accentBgClass,
  navItems,
  children,
}: RoleShellLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, isAuthenticated, signOut } = useAuth();

  const visiblePortals = PORTAL_SWITCH_LINKS.filter((item) => {
    if (!isAuthenticated || !user) return item.role === "customer";
    return user.roles.includes(item.role);
  });

  const renderNavLinks = (onNavigate?: () => void) => (
    <nav className="space-y-1">
      {navItems.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-emerald-50 text-emerald-800"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            <span>{item.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation menu"
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            <Link to="/" className="flex items-center gap-2.5">
              <div
                className={`flex h-9 w-9 items-center justify-center rounded-lg text-white ${accentBgClass}`}
              >
                <Sprout className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-base font-bold tracking-tight text-slate-900">
                    GramaKart
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                    {portalTitle}
                  </span>
                </div>
                <p className="hidden text-xs text-slate-500 sm:block">{portalSubtitle}</p>
              </div>
            </Link>
          </div>

          <div className="flex items-center gap-2">
            <div className="hidden items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1 md:flex">
              {visiblePortals.map((portal) => {
                const Icon = portal.icon;
                return (
                  <NavLink
                    key={portal.to}
                    to={portal.to}
                    end={portal.to === "/"}
                    className={({ isActive }) =>
                      `inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium ${
                        isActive
                          ? "bg-white text-slate-900 shadow-xs"
                          : "text-slate-600 hover:text-slate-900"
                      }`
                    }
                  >
                    <Icon className="h-3.5 w-3.5" />
                    {portal.label}
                  </NavLink>
                );
              })}
            </div>

            {isAuthenticated && user ? (
              <div className="flex items-center gap-2">
                <div className="hidden text-right sm:block">
                  <p className="text-xs font-medium text-slate-900">{user.full_name}</p>
                  <p className="text-[11px] text-slate-500">{user.roles.join(" • ")}</p>
                </div>
                <button
                  type="button"
                  onClick={() => void signOut()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign out
                </button>
              </div>
            ) : (
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
              >
                <LogIn className="h-3.5 w-3.5" />
                Sign in
              </Link>
            )}
          </div>
        </div>
      </header>

      {mobileOpen && (
        <div className="border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          {renderNavLinks(() => setMobileOpen(false))}
          <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-100 pt-3 md:hidden">
            {visiblePortals.map((portal) => (
              <Link
                key={portal.to}
                to={portal.to}
                onClick={() => setMobileOpen(false)}
                className="rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700"
              >
                {portal.label}
              </Link>
            ))}
          </div>
        </div>
      )}

      <div className="mx-auto flex w-full max-w-7xl flex-1 gap-6 px-4 py-6 sm:px-6">
        <aside className="hidden w-60 shrink-0 lg:block">
          <div className="sticky top-20 rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
            <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {portalTitle} Menu
            </p>
            {renderNavLinks()}
          </div>
        </aside>

        <main className="min-w-0 flex-1">{children}</main>
      </div>
    </div>
  );
}

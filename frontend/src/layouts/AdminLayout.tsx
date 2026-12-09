import { Outlet } from "react-router-dom";
import {
  BarChart3,
  Building2,
  CheckSquare,
  IndianRupee,
  Percent,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { RoleShellLayout, type NavItem } from "../components/RoleShellLayout";

const ADMIN_NAV: NavItem[] = [
  { to: "/admin", label: "Admin Overview", icon: ShieldCheck, end: true },
  { to: "/admin/sellers", label: "Seller KYC Queue", icon: UserCheck },
  { to: "/admin/catalog", label: "Catalog & Listings", icon: CheckSquare },
  { to: "/admin/warehouses", label: "Warehouses & Hubs", icon: Building2 },
  { to: "/admin/commissions", label: "Commissions", icon: Percent },
  { to: "/admin/settlements", label: "Payouts & Returns", icon: IndianRupee },
  { to: "/admin/analytics", label: "TN Analytics", icon: BarChart3 },
];

export function AdminLayout() {
  return (
    <RoleShellLayout
      portalTitle="Admin Governance"
      portalSubtitle="Verification, Moderation, Commissions & Analytics"
      accentBgClass="bg-slate-800"
      navItems={ADMIN_NAV}
    >
      <Outlet />
    </RoleShellLayout>
  );
}

import { Outlet } from "react-router-dom";
import {
  Boxes,
  Factory,
  FileCheck2,
  LayoutDashboard,
  Sparkles,
  Tag,
  Truck,
} from "lucide-react";
import { RoleShellLayout, type NavItem } from "../components/RoleShellLayout";

const SELLER_NAV: NavItem[] = [
  { to: "/seller", label: "Seller Overview", icon: LayoutDashboard, end: true },
  { to: "/seller/onboarding", label: "KYC & Onboarding", icon: FileCheck2 },
  { to: "/seller/listings", label: "Catalog Offers", icon: Tag },
  { to: "/seller/inventory", label: "Warehouse Stock & ASN", icon: Truck },
  { to: "/seller/erp", label: "Manufacturing ERP", icon: Factory },
  { to: "/seller/ai", label: "AI Demand & Catalog", icon: Sparkles },
  { to: "/seller/settlements", label: "Ledger & Payouts", icon: Boxes },
];

export function SellerLayout() {
  return (
    <RoleShellLayout
      portalTitle="Seller & ERP"
      portalSubtitle="Rural Producers, FPOs & MSME Manufacturers"
      accentBgClass="bg-teal-700"
      navItems={SELLER_NAV}
    >
      <Outlet />
    </RoleShellLayout>
  );
}

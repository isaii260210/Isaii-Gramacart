import { Outlet } from "react-router-dom";
import { Compass, MapPin, PackageCheck, ShoppingBag, ShoppingCart, Store } from "lucide-react";
import { RoleShellLayout, type NavItem } from "../components/RoleShellLayout";

const CUSTOMER_NAV: NavItem[] = [
  { to: "/", label: "Geography & Home", icon: Compass, end: true },
  { to: "/catalog", label: "Shared Catalog", icon: ShoppingBag },
  { to: "/cart", label: "Shopping Cart", icon: ShoppingCart },
  { to: "/orders", label: "Orders & Tracking", icon: PackageCheck },
  { to: "/account/addresses", label: "My Addresses", icon: MapPin },
  { to: "/seller/onboarding", label: "Become a Seller", icon: Store },
];

export function CustomerLayout() {
  return (
    <RoleShellLayout
      portalTitle="Customer Storefront"
      portalSubtitle="Tamil Nadu Marketplace • Platform-Fulfilled"
      accentBgClass="bg-emerald-700"
      navItems={CUSTOMER_NAV}
    >
      <Outlet />
    </RoleShellLayout>
  );
}

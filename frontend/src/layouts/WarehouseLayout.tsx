import { Outlet } from "react-router-dom";
import {
  ClipboardList,
  Layers,
  PackageCheck,
  PackageOpen,
  Send,
  Warehouse,
} from "lucide-react";
import { RoleShellLayout, type NavItem } from "../components/RoleShellLayout";

const WAREHOUSE_NAV: NavItem[] = [
  { to: "/warehouse", label: "Assigned Hubs & Zones", icon: Warehouse, end: true },
  { to: "/warehouse/inbound", label: "Inbound QC Receiving", icon: PackageOpen },
  { to: "/warehouse/inventory", label: "Bins, Lots & Ledger", icon: Layers },
  { to: "/warehouse/orders", label: "Assigned Orders", icon: PackageCheck },
  { to: "/warehouse/picking", label: "Order Pick Tasks", icon: ClipboardList },
  { to: "/warehouse/dispatch", label: "Pack & Dispatch", icon: Send },
];

export function WarehouseLayout() {
  return (
    <RoleShellLayout
      portalTitle="Warehouse Ops"
      portalSubtitle="Receiving, Putaway, Picking, Packing & Dispatch"
      accentBgClass="bg-sky-700"
      navItems={WAREHOUSE_NAV}
    >
      <Outlet />
    </RoleShellLayout>
  );
}

import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import {
  BarChart3,
  Boxes,
  Building2,
  Factory,
  IndianRupee,
  Percent,
  Sparkles,
} from "lucide-react";
import { AuthProvider } from "./AuthContext";
import { PincodeProvider } from "./PincodeContext";
import { PhasePlaceholderPage } from "../components/PhasePlaceholderPage";
import { ProtectedRoute } from "../components/ProtectedRoute";
import { AdminLayout } from "../layouts/AdminLayout";
import { CustomerLayout } from "../layouts/CustomerLayout";
import { SellerLayout } from "../layouts/SellerLayout";
import { WarehouseLayout } from "../layouts/WarehouseLayout";
import { AdminCatalogModerationPage } from "../pages/admin/AdminCatalogModerationPage";
import { AdminOverviewPage } from "../pages/admin/AdminOverviewPage";
import { AdminSellersPage } from "../pages/admin/AdminSellersPage";
import { LoginPage } from "../pages/auth/LoginPage";
import { CartPage } from "../pages/customer/CartPage";
import { CatalogPage } from "../pages/customer/CatalogPage";
import { CheckoutPage } from "../pages/customer/CheckoutPage";
import { CustomerAddressesPage } from "../pages/customer/CustomerAddressesPage";
import { CustomerHomePage } from "../pages/customer/CustomerHomePage";
import { CustomerOrderDetailPage } from "../pages/customer/CustomerOrderDetailPage";
import { CustomerOrdersPage } from "../pages/customer/CustomerOrdersPage";
import { ProductDetailPage } from "../pages/customer/ProductDetailPage";
import { SellerInventoryPage } from "../pages/seller/SellerInventoryPage";
import { SellerListingsPage } from "../pages/seller/SellerListingsPage";
import { SellerOnboardingPage } from "../pages/seller/SellerOnboardingPage";
import { SellerOverviewPage } from "../pages/seller/SellerOverviewPage";
import { WarehouseDispatchPage } from "../pages/warehouse/WarehouseDispatchPage";
import { WarehouseInboundPage } from "../pages/warehouse/WarehouseInboundPage";
import { WarehouseInventoryPage } from "../pages/warehouse/WarehouseInventoryPage";
import { WarehouseOrdersPage } from "../pages/warehouse/WarehouseOrdersPage";
import { WarehouseOverviewPage } from "../pages/warehouse/WarehouseOverviewPage";
import { WarehousePickingPage } from "../pages/warehouse/WarehousePickingPage";
import { useAuth } from "./AuthContext";

function SellerOnboardingShell() {
  const { hasRole } = useAuth();
  return hasRole("seller") ? <SellerLayout /> : <CustomerLayout />;
}

export function App() {
  return (
    <AuthProvider>
      <PincodeProvider>
        <BrowserRouter>
        <Routes>
          {/* Customer Storefront Routes */}
          <Route element={<CustomerLayout />}>
            <Route path="/" element={<CustomerHomePage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/catalog" element={<CatalogPage />} />
            <Route path="/catalog/:productIdOrSlug" element={<ProductDetailPage />} />
            <Route
              path="/cart"
              element={
                <ProtectedRoute allowedRoles={["customer"]}>
                  <CartPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/checkout"
              element={
                <ProtectedRoute allowedRoles={["customer"]}>
                  <CheckoutPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/orders"
              element={
                <ProtectedRoute allowedRoles={["customer"]}>
                  <CustomerOrdersPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/orders/:orderId"
              element={
                <ProtectedRoute allowedRoles={["customer"]}>
                  <CustomerOrderDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/account/addresses"
              element={
                <ProtectedRoute allowedRoles={["customer"]}>
                  <CustomerAddressesPage />
                </ProtectedRoute>
              }
            />
          </Route>

          {/* Customer-accessible Seller Onboarding Route (before 'seller' role is granted) */}
          <Route
            path="/seller/onboarding"
            element={
              <ProtectedRoute allowedRoles={["customer", "seller"]}>
                <SellerOnboardingShell />
              </ProtectedRoute>
            }
          >
            <Route index element={<SellerOnboardingPage />} />
          </Route>

          {/* Seller & Manufacturing ERP Routes */}
          <Route
            path="/seller"
            element={
              <ProtectedRoute allowedRoles={["seller"]}>
                <SellerLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<SellerOverviewPage />} />
            <Route path="listings" element={<SellerListingsPage />} />
            <Route path="inventory" element={<SellerInventoryPage />} />
            <Route
              path="erp"
              element={
                <PhasePlaceholderPage
                  title="Rural Manufacturing ERP"
                  phaseLabel="Phase 7"
                  description="Manage raw materials, suppliers, Bills of Materials, and production orders."
                  icon={Factory}
                  plannedCapabilities={[
                    "Raw material procurement ledger and low-stock alerts",
                    "Atomic BOM consumption on production start",
                  ]}
                />
              }
            />
            <Route
              path="ai"
              element={
                <PhasePlaceholderPage
                  title="AI Demand, Inventory & Catalog Copilot"
                  phaseLabel="Phase 7"
                  description="Local scikit-learn demand forecasting, stockout risk alerts, and catalog drafting."
                  icon={Sparkles}
                  plannedCapabilities={[
                    "7/14/30-day demand forecasts with Recharts visualization",
                    "Stockout risk and recommended production quantities",
                    "TF-IDF assisted catalog drafting",
                  ]}
                />
              }
            />
            <Route
              path="settlements"
              element={
                <PhasePlaceholderPage
                  title="Seller Ledger & Payouts"
                  phaseLabel="Phase 6"
                  description="Track held balances (7-day return window), eligible earnings, and UTR payouts."
                  icon={Boxes}
                  plannedCapabilities={[
                    "Immutable sale credits, commissions, and clawbacks",
                    "Payout batch history and bank UTR tracking",
                  ]}
                />
              }
            />
          </Route>

          {/* Warehouse Staff Routes */}
          <Route
            path="/warehouse"
            element={
              <ProtectedRoute allowedRoles={["warehouse_staff", "admin"]}>
                <WarehouseLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<WarehouseOverviewPage />} />
            <Route path="inbound" element={<WarehouseInboundPage />} />
            <Route path="inventory" element={<WarehouseInventoryPage />} />
            <Route path="orders" element={<WarehouseOrdersPage />} />
            <Route path="picking" element={<WarehousePickingPage />} />
            <Route path="dispatch" element={<WarehouseDispatchPage />} />
          </Route>

          {/* Admin Governance Routes */}
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={["admin"]}>
                <AdminLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<AdminOverviewPage />} />
            <Route path="sellers" element={<AdminSellersPage />} />
            <Route path="catalog" element={<AdminCatalogModerationPage />} />
            <Route
              path="warehouses"
              element={
                <PhasePlaceholderPage
                  title="Warehouse & Staff Management"
                  phaseLabel="Phase 4"
                  description="Configure central hubs, staff assignments, and district serviceability."
                  icon={Building2}
                  plannedCapabilities={[
                    "Manage TN hubs and expansion warehouses",
                    "Assign warehouse_staff and district SLA priorities",
                  ]}
                />
              }
            />
            <Route
              path="commissions"
              element={
                <PhasePlaceholderPage
                  title="Commission Rules Configuration"
                  phaseLabel="Phase 3"
                  description="Configure category and seller commission rates."
                  icon={Percent}
                  plannedCapabilities={[
                    "Category defaults and seller-specific rate overrides",
                  ]}
                />
              }
            />
            <Route
              path="settlements"
              element={
                <PhasePlaceholderPage
                  title="Returns, Refunds & Seller Payouts"
                  phaseLabel="Phase 6"
                  description="Approve return refunds and execute seller payout batches."
                  icon={IndianRupee}
                  plannedCapabilities={[
                    "Batch matured seller_ledger_entries into seller_payouts",
                    "Record NEFT/IMPS UTR references",
                  ]}
                />
              }
            />
            <Route
              path="analytics"
              element={
                <PhasePlaceholderPage
                  title="Tamil Nadu Marketplace Analytics"
                  phaseLabel="Phase 6"
                  description="GMV, district coverage, and warehouse fulfilment SLA dashboards."
                  icon={BarChart3}
                  plannedCapabilities={[
                    "District-level order volume and GMV charts via Recharts",
                    "Warehouse SLA and seller funnel analytics",
                  ]}
                />
              }
            />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      </PincodeProvider>
    </AuthProvider>
  );
}

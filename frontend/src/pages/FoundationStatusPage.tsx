import { useEffect, useState } from "react";
import { RefreshCw, Server, Store, Warehouse, ShieldCheck, ShoppingBag } from "lucide-react";
import { fetchBackendHealth } from "../services/healthApi";
import type { ApiErrorShape } from "../services/apiClient";
import type { HealthResponse } from "../types/health";
import { StatusBadge } from "../components/StatusBadge";

const PLANNED_PORTALS = [
  {
    name: "Customer Storefront",
    description: "Browse shared catalog, compare seller offers, track split shipments.",
    icon: ShoppingBag,
  },
  {
    name: "Seller & Manufacturing ERP",
    description: "KYC onboarding, warehouse ASNs, raw materials, BOM, AI demand forecasts.",
    icon: Store,
  },
  {
    name: "Warehouse Operations",
    description: "Inbound QC receiving, bin putaway, FEFO picking, packing, dispatch.",
    icon: Warehouse,
  },
  {
    name: "Admin Governance",
    description: "Seller verification, catalog moderation, commission rules, settlements.",
    icon: ShieldCheck,
  },
];

export function FoundationStatusPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadHealth = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchBackendHealth();
      setHealth(data);
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Backend API is not running yet.");
      setHealth(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadHealth();
  }, []);

  return (
    <div className="space-y-8">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Server className="h-4 w-4 text-emerald-700" />
              Backend Connectivity Probe (GET /api/v1/health)
            </div>
            <p className="text-sm text-slate-600">
              Verifies the React + Axios client can communicate with FastAPI and checks Supabase
              PostgreSQL configuration safely.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadHealth()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Recheck
          </button>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-3">
          {loading && <StatusBadge variant="neutral" label="Checking API..." />}
          {!loading && health && (
            <>
              <StatusBadge variant="success" label={`${health.service} (${health.version})`} />
              <StatusBadge
                variant={health.database.status === "connected" ? "success" : "warning"}
                label={`Database: ${health.database.status}`}
              />
            </>
          )}
          {!loading && error && (
            <StatusBadge variant="warning" label={`API offline: ${error}`} />
          )}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
          Role Portals Scheduled for Phase 2B+
        </h2>
        <div className="grid gap-4 sm:grid-cols-2">
          {PLANNED_PORTALS.map((portal) => {
            const Icon = portal.icon;
            return (
              <div
                key={portal.name}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex items-center gap-2.5">
                  <Icon className="h-5 w-5 text-emerald-700" />
                  <h3 className="font-semibold text-slate-900">{portal.name}</h3>
                </div>
                <p className="mt-2 text-sm text-slate-600">{portal.description}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}

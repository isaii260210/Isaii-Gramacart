import { useEffect, useState } from "react";
import { Building2, Loader2 } from "lucide-react";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchAdminWarehouses } from "../../services/portalApi";
import type { WarehouseSummary } from "../../types/portals";

export function AdminOverviewPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        setWarehouses(await fetchAdminWarehouses());
      } catch (err) {
        setError((err as ApiErrorShape).message);
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex items-center gap-2.5">
        <Building2 className="h-5 w-5 text-slate-800" />
        <h1 className="text-lg font-semibold text-slate-900">Admin Governance Foundation</h1>
      </div>
      <p className="mt-1 text-sm text-slate-600">
        Protected by admin RBAC via GET /api/v1/admin/warehouses.
      </p>

      {loading && (
        <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading central warehouses...
        </div>
      )}
      {!loading && error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {!loading && !error && (
        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {warehouses.map((wh) => (
            <div key={wh.id} className="rounded-lg border border-slate-200 bg-slate-50 p-4">
              <p className="text-xs font-semibold text-emerald-700">{wh.code}</p>
              <p className="mt-0.5 text-sm font-semibold text-slate-900">{wh.name}</p>
              <p className="mt-1 text-xs text-slate-500">{wh.city}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

import { useEffect, useState } from "react";
import { Loader2, Warehouse } from "lucide-react";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchMyWarehouses, fetchWarehouseZones } from "../../services/portalApi";
import type { WarehouseSummary, WarehouseZoneItem } from "../../types/portals";

export function WarehouseOverviewPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [zones, setZones] = useState<WarehouseZoneItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const list = await fetchMyWarehouses();
        setWarehouses(list);
        if (list[0]) {
          setZones(await fetchWarehouseZones(list[0].id));
        }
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
        <Warehouse className="h-5 w-5 text-sky-700" />
        <h1 className="text-lg font-semibold text-slate-900">Assigned Warehouses</h1>
      </div>
      <p className="mt-1 text-sm text-slate-600">
        Scoped to your warehouse_staff_assignments via GET /api/v1/warehouse/my-warehouses.
      </p>

      {loading && (
        <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading assigned warehouses...
        </div>
      )}
      {!loading && error && (
        <div className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {!loading && !error && warehouses.length === 0 && (
        <p className="mt-4 text-sm text-slate-500">
          No warehouses are currently assigned to your staff account.
        </p>
      )}
      {!loading && warehouses.length > 0 && (
        <div className="mt-4 space-y-4">
          {warehouses.map((wh) => (
            <div key={wh.id} className="rounded-lg border border-slate-200 p-4">
              <p className="font-semibold text-slate-900">
                {wh.code} — {wh.name}
              </p>
              <p className="text-xs text-slate-500">
                {wh.address_line1}, {wh.city}
              </p>
            </div>
          ))}
          {zones.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Zones in Primary Assigned Hub
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {zones.map((z) => (
                  <span
                    key={z.id}
                    className="rounded-md border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs text-sky-800"
                  >
                    {z.code} ({z.zone_type})
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

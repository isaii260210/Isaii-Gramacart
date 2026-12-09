import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, PackageCheck, RefreshCw, ShieldAlert } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchWarehouseOrders } from "../../services/ordersApi";
import { fetchMyWarehouses } from "../../services/portalApi";
import type { WarehouseOrderSummary } from "../../types/orders";
import type { WarehouseSummary } from "../../types/portals";

export function WarehouseOrdersPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [selectedWhId, setSelectedWhId] = useState("");
  const [orders, setOrders] = useState<WarehouseOrderSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const list = await fetchMyWarehouses();
        setWarehouses(list);
        if (list[0]) setSelectedWhId(list[0].id);
      } catch (err) {
        setError((err as ApiErrorShape).message || "Failed to load assigned warehouses.");
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, []);

  const loadOrders = useCallback(async () => {
    if (!selectedWhId) return;
    setLoading(true);
    setError(null);
    try {
      setOrders(await fetchWarehouseOrders(selectedWhId));
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load warehouse orders.");
    } finally {
      setLoading(false);
    }
  }, [selectedWhId]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <PackageCheck className="h-5 w-5 text-sky-700" />
            Assigned Warehouse Orders
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Confirmed customer orders allocated to this fulfillment hub across picking, packing, and
            dispatch.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedWhId}
            onChange={(e) => setSelectedWhId(e.target.value)}
            aria-label="Assigned Warehouse"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800"
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code} — {w.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => void loadOrders()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-2.5">Order</th>
              <th className="px-4 py-2.5">Recipient / PIN</th>
              <th className="px-4 py-2.5">Pick Task</th>
              <th className="px-4 py-2.5 text-right">Pick Qty</th>
              <th className="px-4 py-2.5">Shipment</th>
              <th className="px-4 py-2.5 text-right">Workflow</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  Loading warehouse orders...
                </td>
              </tr>
            ) : orders.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No orders currently queued at this warehouse.
                </td>
              </tr>
            ) : (
              orders.map((row) => (
                <tr key={row.pick_task_id}>
                  <td className="px-4 py-3">
                    <span className="font-mono font-semibold text-slate-900">
                      {row.order_number}
                    </span>
                    <div className="mt-0.5">
                      <StatusBadge
                        variant={row.order_status === "shipped" ? "success" : "warning"}
                        label={row.order_status}
                      />
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">
                    <p className="font-medium text-slate-900">{row.recipient_name || "Customer"}</p>
                    <p className="text-slate-500">
                      {row.delivery_city} {row.delivery_pincode ? `(${row.delivery_pincode})` : ""}
                    </p>
                  </td>
                  <td className="px-4 py-3">
                    <span className="font-mono text-slate-800">{row.pick_task_number}</span>
                    <span className="block text-slate-500">
                      {row.pick_status}
                      {row.assigned_to_name ? ` • ${row.assigned_to_name}` : ""}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right font-semibold text-slate-900">
                    {row.total_qty_picked} / {row.total_qty_to_pick}
                  </td>
                  <td className="px-4 py-3">
                    {row.shipment_number ? (
                      <>
                        <span className="font-mono text-slate-800">{row.shipment_number}</span>
                        <span className="block text-slate-500">
                          {row.shipment_status}
                          {row.awb_tracking_number ? ` • ${row.awb_tracking_number}` : ""}
                        </span>
                      </>
                    ) : (
                      <span className="text-slate-400">Awaiting pick</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {row.pick_status !== "picked" && row.pick_status !== "cancelled" ? (
                      <Link
                        to="/warehouse/picking"
                        className="inline-flex items-center gap-1 rounded bg-sky-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-sky-800"
                      >
                        Go to Picking
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    ) : row.shipment_status &&
                      ["pending_pack", "packed", "ready_for_dispatch"].includes(
                        row.shipment_status
                      ) ? (
                      <Link
                        to="/warehouse/dispatch"
                        className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-emerald-800"
                      >
                        Pack &amp; Dispatch
                        <ArrowRight className="h-3 w-3" />
                      </Link>
                    ) : (
                      <span className="text-slate-400">Completed</span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

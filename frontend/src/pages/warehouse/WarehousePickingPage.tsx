import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, ClipboardList, Hand, RefreshCw, ShieldAlert } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  claimWarehousePickTask,
  completeWarehousePickTask,
  fetchWarehousePickTasks,
} from "../../services/ordersApi";
import { fetchMyWarehouses } from "../../services/portalApi";
import type { PickTaskDetail } from "../../types/orders";
import type { WarehouseSummary } from "../../types/portals";

export function WarehousePickingPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [selectedWhId, setSelectedWhId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [tasks, setTasks] = useState<PickTaskDetail[]>([]);

  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const list = await fetchMyWarehouses();
        setWarehouses(list);
        if (list[0]) setSelectedWhId(list[0].id);
      } catch (err) {
        setError((err as ApiErrorShape).message || "Failed to load warehouses.");
      } finally {
        setLoading(false);
      }
    };
    void init();
  }, []);

  const loadTasks = useCallback(async () => {
    if (!selectedWhId) return;
    setLoading(true);
    setError(null);
    try {
      setTasks(await fetchWarehousePickTasks(selectedWhId, statusFilter || undefined));
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load pick tasks.");
    } finally {
      setLoading(false);
    }
  }, [selectedWhId, statusFilter]);

  useEffect(() => {
    void loadTasks();
  }, [loadTasks]);

  const handleClaim = async (taskId: string) => {
    if (!selectedWhId) return;
    setBusyId(taskId);
    setError(null);
    setNotice(null);
    try {
      const updated = await claimWarehousePickTask(selectedWhId, taskId);
      setNotice(`Accepted pick task ${updated.task_number}.`);
      await loadTasks();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to claim pick task.");
    } finally {
      setBusyId(null);
    }
  };

  const handleCompletePick = async (task: PickTaskDetail) => {
    if (!selectedWhId) return;
    setBusyId(task.id);
    setError(null);
    setNotice(null);
    try {
      const shipment = await completeWarehousePickTask(
        selectedWhId,
        task.id,
        task.items.map((it) => ({
          pick_task_item_id: it.id,
          qty_picked: it.qty_to_pick,
        }))
      );
      setNotice(
        `Confirmed all picked quantities for ${task.task_number}. Staged shipment ${shipment.shipment_number} for packing.`
      );
      await loadTasks();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to complete picking.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <ClipboardList className="h-5 w-5 text-sky-700" />
            Order Pick Tasks
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Accept queued pick tasks, retrieve allocated units from assigned bins/lots, and confirm
            picked quantities to stage packing.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedWhId}
            onChange={(e) => setSelectedWhId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800"
          >
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.code} — {w.name}
              </option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          >
            <option value="">All Tasks</option>
            <option value="queued">Queued</option>
            <option value="picking">Picking</option>
            <option value="picked">Picked</option>
          </select>
          <button
            type="button"
            onClick={() => void loadTasks()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {notice && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : tasks.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No pick tasks match this filter.
        </div>
      ) : (
        <div className="space-y-4">
          {tasks.map((task) => (
            <div
              key={task.id}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-mono text-base font-bold text-slate-900">
                      {task.task_number}
                    </h2>
                    <StatusBadge
                      variant={task.status === "picked" ? "success" : "warning"}
                      label={task.status}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Order: <span className="font-mono font-semibold">{task.order_number}</span> •
                    Order Status: {task.order_status}
                    {task.assigned_to_name ? ` • Picker: ${task.assigned_to_name}` : ""}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {(task.status === "queued" || task.status === "assigned") && (
                    <button
                      type="button"
                      disabled={busyId === task.id}
                      onClick={() => void handleClaim(task.id)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
                    >
                      <Hand className="h-3.5 w-3.5" />
                      Accept Pick Task
                    </button>
                  )}
                  {(task.status === "assigned" || task.status === "picking") && (
                    <button
                      type="button"
                      disabled={busyId === task.id}
                      onClick={() => void handleCompletePick(task)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Confirm All Picked &amp; Stage Packing
                    </button>
                  )}
                </div>
              </div>

              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-1.5 pr-3">Product / Variant</th>
                      <th className="py-1.5 pr-3">SKU</th>
                      <th className="py-1.5 pr-3">Bin</th>
                      <th className="py-1.5 pr-3">Lot</th>
                      <th className="py-1.5 pr-3 text-right">To Pick</th>
                      <th className="py-1.5 text-right">Picked</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {task.items.map((it) => (
                      <tr key={it.id}>
                        <td className="py-2 pr-3 font-medium text-slate-900">
                          {it.product_title} ({it.variant_label})
                        </td>
                        <td className="py-2 pr-3 font-mono text-slate-600">{it.sku_code}</td>
                        <td className="py-2 pr-3 font-mono font-semibold text-sky-800">
                          {it.bin_code}
                        </td>
                        <td className="py-2 pr-3 font-mono text-slate-700">{it.lot_number}</td>
                        <td className="py-2 pr-3 text-right font-semibold">{it.qty_to_pick}</td>
                        <td className="py-2 text-right font-semibold text-emerald-700">
                          {it.qty_picked}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

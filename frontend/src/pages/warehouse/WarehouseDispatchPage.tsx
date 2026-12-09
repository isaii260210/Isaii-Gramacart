import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Box, CheckCircle2, RefreshCw, Send, ShieldAlert } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  dispatchWarehouseShipment,
  fetchWarehouseShipments,
  packWarehouseShipment,
} from "../../services/ordersApi";
import { fetchMyWarehouses } from "../../services/portalApi";
import type { WarehouseShipmentDetail } from "../../types/orders";
import type { WarehouseSummary } from "../../types/portals";

export function WarehouseDispatchPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [selectedWhId, setSelectedWhId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [shipments, setShipments] = useState<WarehouseShipmentDetail[]>([]);

  const [packTargetId, setPackTargetId] = useState<string | null>(null);
  const [weightGrams, setWeightGrams] = useState("650");
  const [dimensionsCm, setDimensionsCm] = useState("22x16x10");

  const [dispatchTargetId, setDispatchTargetId] = useState<string | null>(null);
  const [carrierName, setCarrierName] = useState("India Post Express");
  const [awbNumber, setAwbNumber] = useState("");

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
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

  const loadShipments = useCallback(async () => {
    if (!selectedWhId) return;
    setLoading(true);
    setError(null);
    try {
      setShipments(await fetchWarehouseShipments(selectedWhId, statusFilter || undefined));
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load shipments.");
    } finally {
      setLoading(false);
    }
  }, [selectedWhId, statusFilter]);

  useEffect(() => {
    void loadShipments();
  }, [loadShipments]);

  const handlePackSubmit = async (e: FormEvent, shipmentId: string) => {
    e.preventDefault();
    if (!selectedWhId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await packWarehouseShipment(selectedWhId, shipmentId, {
        package_weight_grams: Number(weightGrams),
        package_dimensions_cm: dimensionsCm.trim() || null,
      });
      setNotice(`Shipment ${updated.shipment_number} packed and ready for carrier handover.`);
      setPackTargetId(null);
      await loadShipments();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Packing failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDispatchSubmit = async (e: FormEvent, shipmentId: string) => {
    e.preventDefault();
    if (!selectedWhId || !awbNumber.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await dispatchWarehouseShipment(selectedWhId, shipmentId, {
        carrier_name: carrierName.trim(),
        awb_tracking_number: awbNumber.trim(),
      });
      setNotice(
        `Shipment ${updated.shipment_number} dispatched (AWB ${updated.awb_tracking_number}). Warehouse stock & reservations deducted.`
      );
      setDispatchTargetId(null);
      setAwbNumber("");
      await loadShipments();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Dispatch failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <Send className="h-5 w-5 text-sky-700" />
            Packing &amp; Dispatch Staging
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Weigh and seal picked parcels, record courier AWB numbers, and dispatch stock
            atomically.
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
            <option value="">All Shipments</option>
            <option value="pending_pack">Pending Pack</option>
            <option value="packed">Packed</option>
            <option value="dispatched">Dispatched</option>
          </select>
          <button
            type="button"
            onClick={() => void loadShipments()}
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
      ) : shipments.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No shipments queued for packing or dispatch. Complete a pick task first.
        </div>
      ) : (
        <div className="space-y-4">
          {shipments.map((shp) => (
            <div
              key={shp.id}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="font-mono text-base font-bold text-slate-900">
                      {shp.shipment_number}
                    </h2>
                    <StatusBadge
                      variant={shp.status === "dispatched" ? "success" : "warning"}
                      label={shp.status}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    Order: <span className="font-mono font-semibold">{shp.order_number}</span> •{" "}
                    {shp.recipient_name || "Customer"} — {shp.delivery_city}{" "}
                    {shp.delivery_pincode ? `(${shp.delivery_pincode})` : ""}
                    {shp.awb_tracking_number
                      ? ` • ${shp.carrier_name}: ${shp.awb_tracking_number}`
                      : ""}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {shp.status === "pending_pack" && (
                    <button
                      type="button"
                      onClick={() => {
                        setPackTargetId(packTargetId === shp.id ? null : shp.id);
                        setDispatchTargetId(null);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800"
                    >
                      <Box className="h-3.5 w-3.5" />
                      Record Packing
                    </button>
                  )}
                  {(shp.status === "packed" || shp.status === "ready_for_dispatch") && (
                    <button
                      type="button"
                      onClick={() => {
                        setDispatchTargetId(dispatchTargetId === shp.id ? null : shp.id);
                        setPackTargetId(null);
                        setAwbNumber(`AWB-${shp.shipment_number.slice(-6)}`);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                    >
                      <Send className="h-3.5 w-3.5" />
                      Dispatch Parcel
                    </button>
                  )}
                </div>
              </div>

              {packTargetId === shp.id && (
                <form
                  onSubmit={(e) => void handlePackSubmit(e, shp.id)}
                  className="mt-4 grid gap-3 rounded-lg border border-sky-200 bg-sky-50/60 p-4 sm:grid-cols-3"
                >
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Package Weight (grams)
                    </label>
                    <input
                      type="number"
                      min={1}
                      required
                      value={weightGrams}
                      onChange={(e) => setWeightGrams(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Dimensions (cm, LxWxH)
                    </label>
                    <input
                      type="text"
                      value={dimensionsCm}
                      onChange={(e) => setDimensionsCm(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
                    >
                      Confirm Packed
                    </button>
                  </div>
                </form>
              )}

              {dispatchTargetId === shp.id && (
                <form
                  onSubmit={(e) => void handleDispatchSubmit(e, shp.id)}
                  className="mt-4 grid gap-3 rounded-lg border border-emerald-200 bg-emerald-50/60 p-4 sm:grid-cols-3"
                >
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Carrier Name
                    </label>
                    <input
                      type="text"
                      required
                      minLength={2}
                      value={carrierName}
                      onChange={(e) => setCarrierName(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      AWB Tracking Number
                    </label>
                    <input
                      type="text"
                      required
                      minLength={3}
                      value={awbNumber}
                      onChange={(e) => setAwbNumber(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                    />
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={busy}
                      className="w-full rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                    >
                      Confirm Dispatch &amp; Deduct Stock
                    </button>
                  </div>
                </form>
              )}

              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-1.5 pr-3">Product / Variant</th>
                      <th className="py-1.5 pr-3">SKU</th>
                      <th className="py-1.5 pr-3">Lot</th>
                      <th className="py-1.5 text-right">Qty</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {shp.items.map((it) => (
                      <tr key={it.id}>
                        <td className="py-2 pr-3 font-medium text-slate-900">
                          {it.product_title} ({it.variant_label})
                        </td>
                        <td className="py-2 pr-3 font-mono text-slate-600">{it.sku_code}</td>
                        <td className="py-2 pr-3 font-mono text-slate-700">{it.lot_number}</td>
                        <td className="py-2 text-right font-semibold">{it.quantity}</td>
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

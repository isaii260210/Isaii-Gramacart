import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, PackageOpen, Plus, RefreshCw, ShieldAlert, Truck } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  confirmWarehouseInboundReceipt,
  createWarehouseBin,
  fetchWarehouseBins,
  fetchWarehouseInbounds,
  markWarehouseInboundArrived,
} from "../../services/inventoryApi";
import { fetchMyWarehouses, fetchWarehouseZones } from "../../services/portalApi";
import type { InboundShipmentDetail, WarehouseBinItem } from "../../types/inventory";
import type { WarehouseSummary, WarehouseZoneItem } from "../../types/portals";

interface LineReceiveDraft {
  received_good_qty: string;
  received_damaged_qty: string;
  target_bin_id: string;
  quarantine_bin_id: string;
  lot_number: string;
  manufactured_date: string;
  expiry_date: string;
  inspection_notes: string;
}

const CONFIRMABLE_STATUSES = new Set(["submitted", "in_transit", "arrived", "inspecting"]);

function statusVariant(status: string): "success" | "warning" | "neutral" {
  if (status === "received_complete") return "success";
  if (status === "received_partial" || status === "arrived" || status === "inspecting") {
    return "warning";
  }
  return "neutral";
}

export function WarehouseInboundPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [selectedWhId, setSelectedWhId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [zones, setZones] = useState<WarehouseZoneItem[]>([]);
  const [bins, setBins] = useState<WarehouseBinItem[]>([]);
  const [shipments, setShipments] = useState<InboundShipmentDetail[]>([]);

  const [expandedInboundId, setExpandedInboundId] = useState<string | null>(null);
  const [lineDrafts, setLineDrafts] = useState<Record<string, LineReceiveDraft>>({});
  const [receiptNotes, setReceiptNotes] = useState("");

  // Inline quick bin creation for hubs without pre-seeded bins
  const [showBinCreator, setShowBinCreator] = useState(false);
  const [newBinZoneId, setNewBinZoneId] = useState("");
  const [newBinCode, setNewBinCode] = useState("STR-A01");
  const [newBinPickable, setNewBinPickable] = useState(true);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadWarehouses = async () => {
      setLoading(true);
      setError(null);
      try {
        const list = await fetchMyWarehouses();
        setWarehouses(list);
        if (list[0]) {
          setSelectedWhId(list[0].id);
        }
      } catch (err) {
        setError((err as ApiErrorShape).message || "Failed to load assigned warehouses.");
      } finally {
        setLoading(false);
      }
    };
    void loadWarehouses();
  }, []);

  const loadWarehouseData = useCallback(async () => {
    if (!selectedWhId) return;
    setLoading(true);
    setError(null);
    try {
      const [zoneRows, binRows, asnRows] = await Promise.all([
        fetchWarehouseZones(selectedWhId),
        fetchWarehouseBins(selectedWhId),
        fetchWarehouseInbounds(selectedWhId, statusFilter || undefined),
      ]);
      setZones(zoneRows);
      setBins(binRows);
      setShipments(asnRows);
      const storageZone = zoneRows.find((z) => z.zone_type === "storage") ?? zoneRows[0];
      if (storageZone) {
        setNewBinZoneId((prev) => prev || storageZone.id);
      }
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load inbound queue.");
    } finally {
      setLoading(false);
    }
  }, [selectedWhId, statusFilter]);

  useEffect(() => {
    void loadWarehouseData();
  }, [loadWarehouseData]);

  const activeBins = bins.filter((b) => b.is_active);
  const defaultTargetBin =
    activeBins.find((b) => b.is_pickable) ?? activeBins[0] ?? null;
  const defaultQuarantineBin =
    activeBins.find((b) => b.zone_type === "quarantine") ?? null;

  const openInspectionForm = (asn: InboundShipmentDetail) => {
    setExpandedInboundId(asn.id);
    setReceiptNotes("");
    const drafts: Record<string, LineReceiveDraft> = {};
    for (const item of asn.items) {
      drafts[item.id] = {
        received_good_qty: String(item.expected_qty),
        received_damaged_qty: "0",
        target_bin_id: defaultTargetBin?.id ?? "",
        quarantine_bin_id: defaultQuarantineBin?.id ?? "",
        lot_number: "",
        manufactured_date: "",
        expiry_date: item.expiry_date ?? "",
        inspection_notes: item.inspection_notes ?? "",
      };
    }
    setLineDrafts(drafts);
  };

  const updateLineDraft = (itemId: string, field: keyof LineReceiveDraft, value: string) => {
    setLineDrafts((prev) => ({
      ...prev,
      [itemId]: {
        ...prev[itemId],
        [field]: value,
      },
    }));
  };

  const handleCreateBin = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedWhId || !newBinZoneId || !newBinCode.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await createWarehouseBin(selectedWhId, {
        zone_id: newBinZoneId,
        bin_code: newBinCode.trim().toUpperCase(),
        is_pickable: newBinPickable,
      });
      setNotice(`Bin ${newBinCode.trim().toUpperCase()} created.`);
      setShowBinCreator(false);
      await loadWarehouseData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to create bin.");
    } finally {
      setBusy(false);
    }
  };

  const handleMarkArrived = async (inboundId: string) => {
    if (!selectedWhId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await markWarehouseInboundArrived(selectedWhId, inboundId);
      setNotice("Shipment marked as arrived at receiving dock.");
      await loadWarehouseData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to mark arrival.");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmReceipt = async (e: FormEvent, asn: InboundShipmentDetail) => {
    e.preventDefault();
    if (!selectedWhId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const items = asn.items.map((item) => {
        const draft = lineDrafts[item.id];
        const goodQty = Number(draft?.received_good_qty ?? 0);
        const dmgQty = Number(draft?.received_damaged_qty ?? 0);
        return {
          inbound_item_id: item.id,
          received_good_qty: Number.isNaN(goodQty) ? 0 : goodQty,
          received_damaged_qty: Number.isNaN(dmgQty) ? 0 : dmgQty,
          target_bin_id: goodQty > 0 ? draft?.target_bin_id || null : null,
          quarantine_bin_id: dmgQty > 0 ? draft?.quarantine_bin_id || null : null,
          lot_number: draft?.lot_number.trim() || null,
          manufactured_date: draft?.manufactured_date || null,
          expiry_date: draft?.expiry_date || null,
          inspection_notes: draft?.inspection_notes.trim() || null,
        };
      });

      const confirmed = await confirmWarehouseInboundReceipt(selectedWhId, asn.id, {
        notes: receiptNotes.trim() || null,
        items,
      });
      setNotice(
        `Confirmed ${confirmed.asn_number} (${confirmed.status}). Lots, balances, and audit ledger updated.`
      );
      setExpandedInboundId(null);
      await loadWarehouseData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to confirm inbound receipt.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <PackageOpen className="h-5 w-5 text-sky-700" />
            <h1 className="text-lg font-semibold text-slate-900">Inbound Receiving &amp; QC Dock</h1>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Inspect incoming seller ASNs, record accepted vs. rejected units with lot/expiry
            traceability, and confirm stock into warehouse bins.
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

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter Status"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="">All Incoming ASNs</option>
            <option value="submitted">Submitted</option>
            <option value="arrived">Arrived</option>
            <option value="received_partial">Received Partial</option>
            <option value="received_complete">Received Complete</option>
          </select>

          <button
            type="button"
            onClick={() => void loadWarehouseData()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>

          <button
            type="button"
            onClick={() => setShowBinCreator((v) => !v)}
            className="inline-flex items-center gap-1 rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Add Bin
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

      {!loading && warehouses.length === 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
          No warehouses are assigned to your account yet. Contact an Administrator to assign a hub.
        </div>
      )}

      {selectedWhId && !loading && activeBins.length === 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          This warehouse has zones but no active bins configured yet. Create at least one storage
          bin below before confirming inbound receipts.
        </div>
      )}

      {(showBinCreator || (selectedWhId && !loading && activeBins.length === 0)) && zones.length > 0 && (
        <form
          onSubmit={(e) => void handleCreateBin(e)}
          className="grid gap-3 rounded-xl border border-sky-200 bg-sky-50/50 p-4 sm:grid-cols-4"
        >
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Zone</label>
            <select
              value={newBinZoneId}
              onChange={(e) => setNewBinZoneId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            >
              {zones.map((z) => (
                <option key={z.id} value={z.id}>
                  {z.code} ({z.zone_type})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Bin Code</label>
            <input
              type="text"
              required
              value={newBinCode}
              onChange={(e) => setNewBinCode(e.target.value)}
              placeholder="e.g. STR-A01"
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            />
          </div>
          <div className="flex items-end">
            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={newBinPickable}
                onChange={(e) => setNewBinPickable(e.target.checked)}
                className="rounded border-slate-300"
              />
              Pickable (Customer Sellable)
            </label>
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={busy}
              className="w-full rounded-lg bg-sky-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-sky-800 disabled:opacity-50"
            >
              Create Warehouse Bin
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : shipments.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          <Truck className="mx-auto mb-2 h-6 w-6 text-slate-400" />
          No inbound deliveries found for this warehouse filter.
        </div>
      ) : (
        <div className="space-y-4">
          {shipments.map((asn) => {
            const isConfirmable = CONFIRMABLE_STATUSES.has(asn.status);
            const isExpanded = expandedInboundId === asn.id;
            return (
              <div
                key={asn.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h2 className="text-base font-semibold text-slate-900">{asn.asn_number}</h2>
                      <StatusBadge variant={statusVariant(asn.status)} label={asn.status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      Seller: <span className="font-medium text-slate-800">{asn.seller_business_name}</span>
                      {asn.carrier_name ? ` • Carrier: ${asn.carrier_name}` : ""}
                      {asn.tracking_reference ? ` (${asn.tracking_reference})` : ""}
                      {asn.expected_arrival_date ? ` • Expected: ${asn.expected_arrival_date}` : ""}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {(asn.status === "submitted" || asn.status === "in_transit") && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleMarkArrived(asn.id)}
                        className="rounded-lg border border-sky-300 bg-sky-50 px-3 py-1.5 text-xs font-medium text-sky-800 hover:bg-sky-100 disabled:opacity-50"
                      >
                        Mark Arrived
                      </button>
                    )}
                    {isConfirmable && (
                      <button
                        type="button"
                        onClick={() =>
                          isExpanded ? setExpandedInboundId(null) : openInspectionForm(asn)
                        }
                        className="rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-800"
                      >
                        {isExpanded ? "Close Inspection" : "Inspect & Confirm Receipt"}
                      </button>
                    )}
                  </div>
                </div>

                {!isExpanded && (
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-1.5 pr-3">Product / Variant</th>
                          <th className="py-1.5 pr-3">SKU</th>
                          <th className="py-1.5 pr-3">Seller Batch / Expiry</th>
                          <th className="py-1.5 pr-3 text-right">Expected</th>
                          <th className="py-1.5 pr-3 text-right">Accepted</th>
                          <th className="py-1.5 text-right">Rejected</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {asn.items.map((it) => (
                          <tr key={it.id}>
                            <td className="py-2 pr-3 font-medium text-slate-800">
                              {it.product_title} ({it.variant_label})
                            </td>
                            <td className="py-2 pr-3 font-mono text-slate-600">{it.sku_code}</td>
                            <td className="py-2 pr-3 text-slate-600">
                              {it.seller_batch_code || "—"}
                              {it.expiry_date ? ` • Exp: ${it.expiry_date}` : ""}
                            </td>
                            <td className="py-2 pr-3 text-right font-medium">{it.expected_qty}</td>
                            <td className="py-2 pr-3 text-right text-emerald-700">
                              {it.received_good_qty}
                            </td>
                            <td className="py-2 text-right text-rose-700">
                              {it.received_damaged_qty}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {isExpanded && isConfirmable && (
                  <form
                    onSubmit={(e) => void handleConfirmReceipt(e, asn)}
                    className="mt-4 space-y-4 border-t border-slate-200 pt-4"
                  >
                    {asn.items.map((item) => {
                      const draft = lineDrafts[item.id];
                      if (!draft) return null;
                      return (
                        <div
                          key={item.id}
                          className="rounded-lg border border-slate-200 bg-slate-50 p-4"
                        >
                          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                            <div>
                              <p className="text-sm font-semibold text-slate-900">
                                {item.product_title} — {item.variant_label}
                              </p>
                              <p className="text-xs text-slate-500">
                                SKU: <span className="font-mono">{item.sku_code}</span> • Expected:{" "}
                                <span className="font-semibold text-slate-800">
                                  {item.expected_qty}
                                </span>
                                {item.seller_batch_code
                                  ? ` • Seller Batch: ${item.seller_batch_code}`
                                  : ""}
                              </p>
                            </div>
                            {item.requires_expiry && (
                              <StatusBadge variant="warning" label="Expiry Required" />
                            )}
                          </div>

                          <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Accepted (Good)
                              </label>
                              <input
                                type="number"
                                min={0}
                                max={item.expected_qty}
                                required
                                value={draft.received_good_qty}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "received_good_qty", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Rejected (Damaged)
                              </label>
                              <input
                                type="number"
                                min={0}
                                max={item.expected_qty}
                                required
                                value={draft.received_damaged_qty}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "received_damaged_qty", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Destination Bin
                              </label>
                              <select
                                value={draft.target_bin_id}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "target_bin_id", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              >
                                <option value="">Select active bin...</option>
                                {activeBins.map((b) => (
                                  <option key={b.id} value={b.id}>
                                    {b.bin_code} ({b.zone_code}
                                    {b.is_pickable ? " • Pickable" : " • Non-Pickable"})
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Quarantine Bin (if rejected)
                              </label>
                              <select
                                value={draft.quarantine_bin_id}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "quarantine_bin_id", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              >
                                <option value="">Auto-select / Fallback</option>
                                {activeBins.map((b) => (
                                  <option key={b.id} value={b.id}>
                                    {b.bin_code} ({b.zone_type})
                                  </option>
                                ))}
                              </select>
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Lot Number (optional)
                              </label>
                              <input
                                type="text"
                                value={draft.lot_number}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "lot_number", e.target.value)
                                }
                                placeholder="Auto-generated"
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Expiry Date {item.requires_expiry ? "*" : "(optional)"}
                              </label>
                              <input
                                type="date"
                                required={
                                  item.requires_expiry && Number(draft.received_good_qty) > 0
                                }
                                value={draft.expiry_date}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "expiry_date", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                          </div>

                          <div className="mt-3 grid gap-3 sm:grid-cols-2">
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Manufactured Date (optional)
                              </label>
                              <input
                                type="date"
                                value={draft.manufactured_date}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "manufactured_date", e.target.value)
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                            <div>
                              <label className="mb-1 block text-xs font-medium text-slate-700">
                                Line QC Inspection Notes
                              </label>
                              <input
                                type="text"
                                value={draft.inspection_notes}
                                onChange={(e) =>
                                  updateLineDraft(item.id, "inspection_notes", e.target.value)
                                }
                                placeholder="e.g. Packaging intact, seals verified"
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                              />
                            </div>
                          </div>
                        </div>
                      );
                    })}

                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <input
                        type="text"
                        value={receiptNotes}
                        onChange={(e) => setReceiptNotes(e.target.value)}
                        placeholder="Receiving dock summary notes (optional)"
                        className="min-w-[260px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                      />
                      <button
                        type="submit"
                        disabled={busy || activeBins.length === 0}
                        className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                      >
                        {busy ? "Confirming..." : "Confirm Receipt & Update Inventory"}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

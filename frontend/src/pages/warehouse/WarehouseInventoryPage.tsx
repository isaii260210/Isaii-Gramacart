import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowRightLeft, CheckCircle2, Layers, Plus, RefreshCw, ShieldAlert, SlidersHorizontal } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  adjustWarehouseInventory,
  createWarehouseBin,
  fetchWarehouseBins,
  fetchWarehouseInventory,
  fetchWarehouseMovements,
  transferWarehouseInventory,
} from "../../services/inventoryApi";
import { fetchMyWarehouses, fetchWarehouseZones } from "../../services/portalApi";
import type {
  InventoryBalanceRow,
  InventoryMovementRow,
  WarehouseBinItem,
  WarehouseInventoryResponse,
} from "../../types/inventory";
import type { WarehouseSummary, WarehouseZoneItem } from "../../types/portals";

export function WarehouseInventoryPage() {
  const [warehouses, setWarehouses] = useState<WarehouseSummary[]>([]);
  const [selectedWhId, setSelectedWhId] = useState("");
  const [tab, setTab] = useState<"balances" | "movements" | "bins">("balances");

  const [inventory, setInventory] = useState<WarehouseInventoryResponse | null>(null);
  const [movements, setMovements] = useState<InventoryMovementRow[]>([]);
  const [zones, setZones] = useState<WarehouseZoneItem[]>([]);
  const [bins, setBins] = useState<WarehouseBinItem[]>([]);
  const [searchText, setSearchText] = useState("");
  const [qcFilter, setQcFilter] = useState("");

  // Adjustment panel
  const [adjustTarget, setAdjustTarget] = useState<InventoryBalanceRow | null>(null);
  const [adjustType, setAdjustType] = useState<"cycle_count_adjustment" | "damage_writeoff">(
    "cycle_count_adjustment"
  );
  const [adjustDelta, setAdjustDelta] = useState("-1");
  const [adjustReason, setAdjustReason] = useState("");

  // Transfer / Putaway panel
  const [transferTarget, setTransferTarget] = useState<InventoryBalanceRow | null>(null);
  const [transferDestBinId, setTransferDestBinId] = useState("");
  const [transferQty, setTransferQty] = useState("1");
  const [transferKind, setTransferKind] = useState<"putaway" | "bin_transfer">("putaway");
  const [transferReason, setTransferReason] = useState("");

  // New bin form
  const [newZoneId, setNewZoneId] = useState("");
  const [newBinCode, setNewBinCode] = useState("");
  const [newBinPickable, setNewBinPickable] = useState(true);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadWarehouses = async () => {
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
    void loadWarehouses();
  }, []);

  const loadData = useCallback(async () => {
    if (!selectedWhId) return;
    setLoading(true);
    setError(null);
    try {
      const [invData, movData, zoneData, binData] = await Promise.all([
        fetchWarehouseInventory(selectedWhId, {
          q: searchText.trim() || undefined,
          qc_status: qcFilter || undefined,
        }),
        fetchWarehouseMovements(selectedWhId),
        fetchWarehouseZones(selectedWhId),
        fetchWarehouseBins(selectedWhId),
      ]);
      setInventory(invData);
      setMovements(movData);
      setZones(zoneData);
      setBins(binData);
      if (zoneData[0]) setNewZoneId((prev) => prev || zoneData[0].id);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load warehouse inventory.");
    } finally {
      setLoading(false);
    }
  }, [selectedWhId, searchText, qcFilter]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleAdjustSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedWhId || !adjustTarget) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await adjustWarehouseInventory(selectedWhId, {
        inventory_balance_id: adjustTarget.id,
        qty_delta: Number(adjustDelta),
        adjustment_type: adjustType,
        reason: adjustReason.trim(),
      });
      setNotice(`Adjusted ${adjustTarget.sku_code} (${adjustTarget.lot_number}) by ${adjustDelta}.`);
      setAdjustTarget(null);
      setAdjustReason("");
      await loadData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Stock adjustment rejected.");
    } finally {
      setBusy(false);
    }
  };

  const handleTransferSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedWhId || !transferTarget || !transferDestBinId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await transferWarehouseInventory(selectedWhId, {
        source_balance_id: transferTarget.id,
        destination_bin_id: transferDestBinId,
        quantity: Number(transferQty),
        movement_kind: transferKind,
        reason: transferReason.trim() || null,
      });
      setNotice(`Transferred ${transferQty} units from ${transferTarget.bin_code}.`);
      setTransferTarget(null);
      setTransferReason("");
      await loadData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Bin transfer rejected.");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateBin = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedWhId || !newZoneId || !newBinCode.trim()) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await createWarehouseBin(selectedWhId, {
        zone_id: newZoneId,
        bin_code: newBinCode.trim().toUpperCase(),
        is_pickable: newBinPickable,
      });
      setNotice(`Created bin ${newBinCode.trim().toUpperCase()}.`);
      setNewBinCode("");
      await loadData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to create warehouse bin.");
    } finally {
      setBusy(false);
    }
  };

  const activeBins = bins.filter((b) => b.is_active);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-sky-700" />
            <h1 className="text-lg font-semibold text-slate-900">
              Warehouse Inventory, Lots &amp; Audit Ledger
            </h1>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Track seller-segregated lot balances, putaway receiving stock to pickable bins, adjust
            stock safely, and review append-only movements.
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
            onClick={() => void loadData()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {inventory && (
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Total On Hand</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {inventory.summary.total_on_hand}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Reserved</p>
            <p className="mt-1 text-2xl font-bold text-amber-700">
              {inventory.summary.total_reserved}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Total Available</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {inventory.summary.total_available}
            </p>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
            <p className="text-xs text-emerald-700">Customer-Sellable Stock</p>
            <p className="mt-1 text-2xl font-bold text-emerald-800">
              {inventory.summary.sellable_available}
            </p>
          </div>
        </div>
      )}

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

      <div className="flex gap-2 border-b border-slate-200">
        {[
          { key: "balances", label: "Inventory Balances" },
          { key: "movements", label: "Movement History" },
          { key: "bins", label: "Zones & Bins" },
        ].map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key as typeof tab)}
            className={`border-b-2 px-4 py-2 text-sm font-medium transition ${
              tab === item.key
                ? "border-sky-700 text-sky-800"
                : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "balances" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Search SKU, product, seller, lot, or bin..."
              className="min-w-[240px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            />
            <select
              value={qcFilter}
              onChange={(e) => setQcFilter(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
            >
              <option value="">All QC Statuses</option>
              <option value="passed">Passed</option>
              <option value="damaged">Damaged</option>
              <option value="quarantined">Quarantined</option>
            </select>
          </div>

          {adjustTarget && (
            <form
              onSubmit={(e) => void handleAdjustSubmit(e)}
              className="space-y-3 rounded-xl border border-amber-300 bg-amber-50/70 p-4"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold text-slate-900">
                  Adjust Stock: {adjustTarget.product_title} ({adjustTarget.sku_code}) • Bin{" "}
                  {adjustTarget.bin_code} • Lot {adjustTarget.lot_number}
                </p>
                <button
                  type="button"
                  onClick={() => setAdjustTarget(null)}
                  className="text-xs text-slate-600 hover:underline"
                >
                  Cancel
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Adjustment Type
                  </label>
                  <select
                    value={adjustType}
                    onChange={(e) =>
                      setAdjustType(
                        e.target.value as "cycle_count_adjustment" | "damage_writeoff"
                      )
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="cycle_count_adjustment">Cycle Count (+/-)</option>
                    <option value="damage_writeoff">Damage Write-off (-)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Qty Delta (non-zero)
                  </label>
                  <input
                    type="number"
                    required
                    value={adjustDelta}
                    onChange={(e) => setAdjustDelta(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Mandatory Audit Reason
                  </label>
                  <input
                    type="text"
                    required
                    minLength={3}
                    value={adjustReason}
                    onChange={(e) => setAdjustReason(e.target.value)}
                    placeholder="e.g. Physical cycle count reconciliation"
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={busy}
                className="rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                Apply Stock Adjustment
              </button>
            </form>
          )}

          {transferTarget && (
            <form
              onSubmit={(e) => void handleTransferSubmit(e)}
              className="space-y-3 rounded-xl border border-sky-300 bg-sky-50/70 p-4"
            >
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold text-slate-900">
                  Putaway / Transfer from {transferTarget.bin_code} ({transferTarget.sku_code} •{" "}
                  {transferTarget.available_qty} available)
                </p>
                <button
                  type="button"
                  onClick={() => setTransferTarget(null)}
                  className="text-xs text-slate-600 hover:underline"
                >
                  Cancel
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-4">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Destination Bin
                  </label>
                  <select
                    required
                    value={transferDestBinId}
                    onChange={(e) => setTransferDestBinId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="">Choose destination bin...</option>
                    {activeBins
                      .filter((b) => b.id !== transferTarget.bin_id)
                      .map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.bin_code} ({b.zone_code}
                          {b.is_pickable ? " • Pickable" : ""})
                        </option>
                      ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Quantity</label>
                  <input
                    type="number"
                    min={1}
                    max={transferTarget.available_qty}
                    required
                    value={transferQty}
                    onChange={(e) => setTransferQty(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Kind</label>
                  <select
                    value={transferKind}
                    onChange={(e) =>
                      setTransferKind(e.target.value as "putaway" | "bin_transfer")
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  >
                    <option value="putaway">Putaway</option>
                    <option value="bin_transfer">Bin Transfer</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Reason</label>
                  <input
                    type="text"
                    value={transferReason}
                    onChange={(e) => setTransferReason(e.target.value)}
                    placeholder="Optional note"
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={busy}
                className="rounded-lg bg-sky-700 px-4 py-1.5 text-xs font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
              >
                Confirm Transfer
              </button>
            </form>
          )}

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Product / SKU</th>
                  <th className="px-4 py-2.5">Seller</th>
                  <th className="px-4 py-2.5">Bin / Zone</th>
                  <th className="px-4 py-2.5">Lot &amp; QC</th>
                  <th className="px-4 py-2.5 text-right">On Hand</th>
                  <th className="px-4 py-2.5 text-right">Reserved</th>
                  <th className="px-4 py-2.5 text-right">Available</th>
                  <th className="px-4 py-2.5">Storefront</th>
                  <th className="px-4 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading ? (
                  <tr>
                    <td colSpan={9} className="px-4 py-6 text-center text-slate-400">
                      Loading inventory balances...
                    </td>
                  </tr>
                ) : !inventory || inventory.items.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="px-4 py-6 text-center text-slate-500">
                      No inventory balances match this filter.
                    </td>
                  </tr>
                ) : (
                  inventory.items.map((row) => (
                    <tr key={row.id} className="hover:bg-slate-50/60">
                      <td className="px-4 py-3">
                        <p className="font-semibold text-slate-900">{row.product_title}</p>
                        <p className="text-slate-500">
                          {row.variant_label} • <span className="font-mono">{row.sku_code}</span>
                        </p>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{row.seller_business_name}</td>
                      <td className="px-4 py-3">
                        <span className="font-medium text-slate-900">{row.bin_code}</span>
                        <span className="block text-slate-500">
                          {row.zone_code} ({row.is_pickable ? "Pickable" : "Non-pickable"})
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span className="font-mono text-slate-800">{row.lot_number}</span>
                        <div className="mt-0.5 flex items-center gap-1.5">
                          <StatusBadge
                            variant={row.qc_status === "passed" ? "success" : "warning"}
                            label={row.qc_status}
                          />
                          {row.expiry_date && (
                            <span className="text-slate-500">Exp {row.expiry_date}</span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right font-semibold text-slate-900">
                        {row.qty_on_hand}
                      </td>
                      <td className="px-4 py-3 text-right text-amber-700">{row.qty_reserved}</td>
                      <td className="px-4 py-3 text-right font-semibold text-emerald-700">
                        {row.available_qty}
                      </td>
                      <td className="px-4 py-3">
                        {row.is_sellable ? (
                          <StatusBadge variant="success" label="Sellable" />
                        ) : (
                          <StatusBadge variant="neutral" label="Not Pickable" />
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex gap-1.5">
                          <button
                            type="button"
                            onClick={() => {
                              setTransferTarget(row);
                              setAdjustTarget(null);
                              setTransferQty(String(Math.max(1, row.available_qty)));
                              setTransferDestBinId("");
                            }}
                            disabled={row.available_qty <= 0}
                            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-40"
                          >
                            <ArrowRightLeft className="h-3 w-3" />
                            Move
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setAdjustTarget(row);
                              setTransferTarget(null);
                              setAdjustDelta("-1");
                            }}
                            className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                          >
                            <SlidersHorizontal className="h-3 w-3" />
                            Adjust
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "movements" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Timestamp</th>
                <th className="px-4 py-2.5">Type</th>
                <th className="px-4 py-2.5">Product / SKU</th>
                <th className="px-4 py-2.5">Bin / Lot</th>
                <th className="px-4 py-2.5 text-right">Delta</th>
                <th className="px-4 py-2.5 text-right">After (On Hand / Res)</th>
                <th className="px-4 py-2.5">Performed By</th>
                <th className="px-4 py-2.5">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {movements.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                    No inventory movement entries recorded yet.
                  </td>
                </tr>
              ) : (
                movements.map((mov) => (
                  <tr key={mov.id}>
                    <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">
                      {new Date(mov.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-800">{mov.movement_type}</td>
                    <td className="px-4 py-2.5">
                      <span className="font-medium text-slate-900">{mov.product_title}</span>{" "}
                      <span className="font-mono text-slate-500">({mov.sku_code})</span>
                    </td>
                    <td className="px-4 py-2.5">
                      {mov.bin_code} • <span className="font-mono">{mov.lot_number}</span>
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-semibold ${
                        mov.qty_on_hand_delta >= 0 ? "text-emerald-700" : "text-rose-700"
                      }`}
                    >
                      {mov.qty_on_hand_delta > 0
                        ? `+${mov.qty_on_hand_delta}`
                        : mov.qty_on_hand_delta}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono">
                      {mov.balance_on_hand_after} / {mov.balance_reserved_after}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {mov.performed_by_name || "System"}
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">{mov.reason || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === "bins" && (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateBin(e)}
            className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-4"
          >
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Zone</label>
              <select
                value={newZoneId}
                onChange={(e) => setNewZoneId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              >
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.code} — {z.name} ({z.zone_type})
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
                placeholder="e.g. STR-B02"
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
              />
            </div>
            <div className="flex items-end">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={newBinPickable}
                  onChange={(e) => setNewBinPickable(e.target.checked)}
                />
                Pickable Storage Bin
              </label>
            </div>
            <div className="flex items-end">
              <button
                type="submit"
                disabled={busy}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-sky-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-sky-800 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                Create Bin
              </button>
            </div>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">Bin Code</th>
                  <th className="px-4 py-2.5">Zone</th>
                  <th className="px-4 py-2.5">Zone Type</th>
                  <th className="px-4 py-2.5">Pickable</th>
                  <th className="px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {bins.map((b) => (
                  <tr key={b.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold text-slate-900">
                      {b.bin_code}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700">
                      {b.zone_code} — {b.zone_name}
                    </td>
                    <td className="px-4 py-2.5 text-slate-600">{b.zone_type}</td>
                    <td className="px-4 py-2.5">
                      {b.is_pickable ? (
                        <StatusBadge variant="success" label="Pickable" />
                      ) : (
                        <StatusBadge variant="neutral" label="Hold / Dock" />
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge
                        variant={b.is_active ? "success" : "warning"}
                        label={b.is_active ? "Active" : "Inactive"}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

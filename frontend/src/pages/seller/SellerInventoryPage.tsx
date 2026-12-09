import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Boxes, CheckCircle2, Plus, RefreshCw, Send, ShieldAlert, Truck } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { searchSharedCatalogForSeller } from "../../services/catalogApi";
import {
  createSellerInbound,
  fetchSellerInbounds,
  fetchSellerInventory,
  fetchSellerTargetWarehouses,
  submitSellerInbound,
} from "../../services/inventoryApi";
import type { SellerCatalogProductSummary } from "../../types/catalog";
import type {
  InboundShipmentDetail,
  SellerInventoryResponse,
  SellerWarehouseHub,
} from "../../types/inventory";

export function SellerInventoryPage() {
  const { user } = useAuth();
  const sellerApproved = user?.seller?.onboarding_status === "approved";

  const [tab, setTab] = useState<"stock" | "asn">("stock");
  const [inventory, setInventory] = useState<SellerInventoryResponse | null>(null);
  const [inbounds, setInbounds] = useState<InboundShipmentDetail[]>([]);
  const [hubs, setHubs] = useState<SellerWarehouseHub[]>([]);
  const [catalogProducts, setCatalogProducts] = useState<SellerCatalogProductSummary[]>([]);

  // Create ASN state
  const [warehouseId, setWarehouseId] = useState("");
  const [variantId, setVariantId] = useState("");
  const [expectedQty, setExpectedQty] = useState("20");
  const [batchCode, setBatchCode] = useState("");
  const [expiryDate, setExpiryDate] = useState("");
  const [carrierName, setCarrierName] = useState("");
  const [trackingRef, setTrackingRef] = useState("");
  const [expectedArrival, setExpectedArrival] = useState("");
  const [submitNow, setSubmitNow] = useState(true);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    if (!sellerApproved) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [invData, asnRows, hubRows, catalogRows] = await Promise.all([
        fetchSellerInventory(),
        fetchSellerInbounds(),
        fetchSellerTargetWarehouses(),
        searchSharedCatalogForSeller(),
      ]);
      setInventory(invData);
      setInbounds(asnRows);
      setHubs(hubRows);
      setCatalogProducts(catalogRows);
      if (hubRows[0]) setWarehouseId((prev) => prev || hubRows[0].id);
      const firstVariant = catalogRows.flatMap((p) => p.variants)[0];
      if (firstVariant) setVariantId((prev) => prev || firstVariant.id);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load seller inventory.");
    } finally {
      setLoading(false);
    }
  }, [sellerApproved]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleCreateAsn = async (e: FormEvent) => {
    e.preventDefault();
    if (!warehouseId || !variantId) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createSellerInbound({
        warehouse_id: warehouseId,
        carrier_name: carrierName.trim() || null,
        tracking_reference: trackingRef.trim() || null,
        expected_arrival_date: expectedArrival || null,
        submit_immediately: submitNow,
        items: [
          {
            variant_id: variantId,
            expected_qty: Number(expectedQty),
            seller_batch_code: batchCode.trim() || null,
            expiry_date: expiryDate || null,
          },
        ],
      });
      setNotice(
        `Inbound ASN ${created.asn_number} (${created.status}) created. Stock becomes available once warehouse staff confirm receipt.`
      );
      setBatchCode("");
      setCarrierName("");
      setTrackingRef("");
      await loadData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to create inbound ASN.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitDraft = async (inboundId: string) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await submitSellerInbound(inboundId);
      setNotice(`Submitted ${updated.asn_number} for warehouse receiving.`);
      await loadData();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to submit ASN.");
    } finally {
      setBusy(false);
    }
  };

  if (!sellerApproved) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        <h1 className="text-base font-semibold">Seller Approval Required</h1>
        <p className="mt-1">
          Your seller account must be approved before you can dispatch inbound shipments or view
          warehouse stock.
        </p>
        <Link
          to="/seller/onboarding"
          className="mt-3 inline-block rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white"
        >
          Go to KYC &amp; Onboarding
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <Boxes className="h-5 w-5 text-teal-700" />
            <h1 className="text-lg font-semibold text-slate-900">
              My Warehouse Stock &amp; Inbound ASNs
            </h1>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Read-only view of your products held at GramaKart hubs and Advance Shipment Notices
            (ASNs) queued for receiving.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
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
            <p className="text-xs text-slate-500">Reserved in Orders</p>
            <p className="mt-1 text-2xl font-bold text-amber-700">
              {inventory.summary.total_reserved}
            </p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <p className="text-xs text-slate-500">Available</p>
            <p className="mt-1 text-2xl font-bold text-slate-900">
              {inventory.summary.total_available}
            </p>
          </div>
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
            <p className="text-xs text-emerald-700">Live Customer-Sellable</p>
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
        <button
          type="button"
          onClick={() => setTab("stock")}
          className={`border-b-2 px-4 py-2 text-sm font-medium ${
            tab === "stock"
              ? "border-teal-700 text-teal-800"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          Warehouse Stock (Read Only)
        </button>
        <button
          type="button"
          onClick={() => setTab("asn")}
          className={`border-b-2 px-4 py-2 text-sm font-medium ${
            tab === "asn"
              ? "border-teal-700 text-teal-800"
              : "border-transparent text-slate-500 hover:text-slate-800"
          }`}
        >
          Inbound ASNs ({inbounds.length})
        </button>
      </div>

      {tab === "stock" && (
        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-2.5">Hub</th>
                <th className="px-4 py-2.5">Product / Variant / SKU</th>
                <th className="px-4 py-2.5">Lot &amp; QC Status</th>
                <th className="px-4 py-2.5">Bin Status</th>
                <th className="px-4 py-2.5 text-right">On Hand</th>
                <th className="px-4 py-2.5 text-right">Reserved</th>
                <th className="px-4 py-2.5 text-right">Available</th>
                <th className="px-4 py-2.5">Storefront</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-400">
                    Loading warehouse stock...
                  </td>
                </tr>
              ) : !inventory || inventory.items.length === 0 ? (
                <tr>
                  <td colSpan={8} className="px-4 py-6 text-center text-slate-500">
                    No inventory received yet. Dispatch an Inbound ASN to a GramaKart hub to stock
                    your offers.
                  </td>
                </tr>
              ) : (
                inventory.items.map((row) => (
                  <tr key={row.id}>
                    <td className="px-4 py-3">
                      <span className="font-semibold text-slate-900">{row.warehouse_code}</span>
                      <span className="block text-slate-500">{row.warehouse_city}</span>
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{row.product_title}</p>
                      <p className="text-slate-500">
                        {row.variant_label} • <span className="font-mono">{row.sku_code}</span>
                      </p>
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
                    <td className="px-4 py-3 text-slate-700">
                      {row.bin_code} ({row.is_pickable ? "Pickable" : "Receiving / Hold"})
                    </td>
                    <td className="px-4 py-3 text-right font-semibold">{row.qty_on_hand}</td>
                    <td className="px-4 py-3 text-right text-amber-700">{row.qty_reserved}</td>
                    <td className="px-4 py-3 text-right font-semibold text-emerald-700">
                      {row.available_qty}
                    </td>
                    <td className="px-4 py-3">
                      {row.is_sellable ? (
                        <StatusBadge variant="success" label="Sellable" />
                      ) : (
                        <StatusBadge variant="neutral" label="Unavailable" />
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {tab === "asn" && (
        <div className="space-y-5">
          <form
            onSubmit={(e) => void handleCreateAsn(e)}
            className="space-y-4 rounded-xl border border-slate-200 bg-white p-5"
          >
            <div className="flex items-center gap-2">
              <Truck className="h-4 w-4 text-teal-700" />
              <h2 className="text-sm font-semibold text-slate-900">
                Dispatch New Inbound Shipment (ASN)
              </h2>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Target GramaKart Hub
                </label>
                <select
                  required
                  value={warehouseId}
                  onChange={(e) => setWarehouseId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  {hubs.map((h) => (
                    <option key={h.id} value={h.id}>
                      {h.code} — {h.name} ({h.city})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Product Variant (Approved Catalog)
                </label>
                <select
                  required
                  value={variantId}
                  onChange={(e) => setVariantId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  {catalogProducts.flatMap((prod) =>
                    prod.variants.map((v) => (
                      <option key={v.id} value={v.id}>
                        {prod.title} — {v.variant_label} ({v.sku_code})
                      </option>
                    ))
                  )}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Expected Quantity
                </label>
                <input
                  type="number"
                  min={1}
                  required
                  value={expectedQty}
                  onChange={(e) => setExpectedQty(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Seller Batch Code (optional)
                </label>
                <input
                  type="text"
                  value={batchCode}
                  onChange={(e) => setBatchCode(e.target.value)}
                  placeholder="e.g. BATCH-DEC-01"
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Expiry Date (if perishable)
                </label>
                <input
                  type="date"
                  value={expiryDate}
                  onChange={(e) => setExpiryDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Carrier Name (optional)
                </label>
                <input
                  type="text"
                  value={carrierName}
                  onChange={(e) => setCarrierName(e.target.value)}
                  placeholder="e.g. KPN Parcel"
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Expected Arrival
                </label>
                <input
                  type="date"
                  value={expectedArrival}
                  onChange={(e) => setExpectedArrival(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={submitNow}
                  onChange={(e) => setSubmitNow(e.target.checked)}
                />
                Submit ASN immediately to warehouse receiving queue
              </label>

              <button
                type="submit"
                disabled={busy || !warehouseId || !variantId}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" />
                {busy ? "Creating..." : "Create Inbound ASN"}
              </button>
            </div>
          </form>

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-4 py-2.5">ASN Number</th>
                  <th className="px-4 py-2.5">Hub</th>
                  <th className="px-4 py-2.5">Items</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {inbounds.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                      No inbound shipments created yet.
                    </td>
                  </tr>
                ) : (
                  inbounds.map((asn) => (
                    <tr key={asn.id}>
                      <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                        {asn.asn_number}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {asn.warehouse_code} — {asn.warehouse_name}
                      </td>
                      <td className="px-4 py-3">
                        {asn.items.map((it) => (
                          <div key={it.id} className="text-slate-700">
                            {it.product_title} ({it.sku_code}): Exp {it.expected_qty}, Good{" "}
                            {it.received_good_qty}, Damaged {it.received_damaged_qty}
                          </div>
                        ))}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge
                          variant={
                            asn.status === "received_complete"
                              ? "success"
                              : asn.status === "submitted" || asn.status === "arrived"
                                ? "warning"
                                : "neutral"
                          }
                          label={asn.status}
                        />
                      </td>
                      <td className="px-4 py-3 text-right">
                        {asn.status === "draft" ? (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() => void handleSubmitDraft(asn.id)}
                            className="inline-flex items-center gap-1 rounded bg-teal-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-teal-800"
                          >
                            <Send className="h-3 w-3" />
                            Submit ASN
                          </button>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

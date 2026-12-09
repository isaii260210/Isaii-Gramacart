import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Plus, Search, Store, Tag } from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  createSellerListing,
  fetchCategories,
  fetchSellerListings,
  proposeCatalogProduct,
  searchSharedCatalogForSeller,
  updateSellerListing,
} from "../../services/catalogApi";
import { fetchDistricts, fetchStates } from "../../services/geographyApi";
import type {
  CategoryItem,
  SellerCatalogProductSummary,
  SellerListingItem,
} from "../../types/catalog";
import type { DistrictItem } from "../../types/geography";

export function SellerListingsPage() {
  const { user } = useAuth();
  const sellerApproved = user?.seller?.onboarding_status === "approved";

  const [tab, setTab] = useState<"listings" | "attach" | "propose">("listings");
  const [listings, setListings] = useState<SellerListingItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [districts, setDistricts] = useState<DistrictItem[]>([]);

  const [searchQuery, setSearchQuery] = useState("");
  const [catalogResults, setCatalogResults] = useState<SellerCatalogProductSummary[]>([]);
  const [selectedVariantId, setSelectedVariantId] = useState("");
  const [offerMrp, setOfferMrp] = useState("280");
  const [offerPrice, setOfferPrice] = useState("240");
  const [offerMinQty, setOfferMinQty] = useState("1");
  const [offerMaxQty, setOfferMaxQty] = useState("25");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editMrp, setEditMrp] = useState("");
  const [editPrice, setEditPrice] = useState("");

  // Proposal form
  const [propCategoryId, setPropCategoryId] = useState("");
  const [propDistrictId, setPropDistrictId] = useState("");
  const [propTitle, setPropTitle] = useState("");
  const [propBrand, setPropBrand] = useState("");
  const [propDescription, setPropDescription] = useState("");
  const [propHsn, setPropHsn] = useState("09103030");
  const [propGst, setPropGst] = useState("5.00");
  const [varSku, setVarSku] = useState("");
  const [varLabel, setVarLabel] = useState("500g Pack");
  const [varUom, setVarUom] = useState("g");
  const [varNetQty, setVarNetQty] = useState("500");
  const [varWeightGrams, setVarWeightGrams] = useState("540");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadBaseData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [cats, statesRes] = await Promise.all([fetchCategories(), fetchStates(true)]);
      setCategories(cats);
      if (cats[0]) {
        setPropCategoryId((prev) => prev || cats[0].id);
        setPropGst(cats[0].default_gst_rate);
      }
      if (statesRes.items[0]) {
        const distRes = await fetchDistricts(statesRes.items[0].id);
        setDistricts(distRes.items);
      }
      if (sellerApproved) {
        const [myRows, sharedRows] = await Promise.all([
          fetchSellerListings(),
          searchSharedCatalogForSeller(),
        ]);
        setListings(myRows);
        setCatalogResults(sharedRows);
      }
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load seller catalog data.");
    } finally {
      setLoading(false);
    }
  }, [sellerApproved]);

  useEffect(() => {
    void loadBaseData();
  }, [loadBaseData]);

  const handleCatalogSearch = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const rows = await searchSharedCatalogForSeller(searchQuery.trim());
      setCatalogResults(rows);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Catalog search failed.");
    }
  };

  const handleCreateOffer = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedVariantId) return;
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      await createSellerListing({
        variant_id: selectedVariantId,
        mrp: Number(offerMrp),
        selling_price: Number(offerPrice),
        min_order_qty: Number(offerMinQty),
        max_order_qty: Number(offerMaxQty),
      });
      setNotice("Offer submitted for Admin approval.");
      setSelectedVariantId("");
      setListings(await fetchSellerListings());
      setTab("listings");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not create seller listing.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleProposeProduct = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const created = await proposeCatalogProduct({
        category_id: propCategoryId,
        origin_district_id: propDistrictId || null,
        title: propTitle,
        brand_or_gi_tag: propBrand || null,
        description: propDescription,
        hsn_code: propHsn,
        gst_rate: Number(propGst),
        variants: [
          {
            sku_code: varSku,
            variant_label: varLabel,
            unit_of_measure: varUom,
            net_quantity: Number(varNetQty),
            gross_weight_grams: Number(varWeightGrams),
          },
        ],
      });
      setNotice(`Proposed "${created.title}" (${created.moderation_status}). Admin approval is required before adding offers.`);
      setPropTitle("");
      setPropBrand("");
      setPropDescription("");
      setVarSku("");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not submit product proposal.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleSaveEdit = async (listingId: string) => {
    setSubmitting(true);
    setError(null);
    try {
      await updateSellerListing(listingId, {
        mrp: Number(editMrp),
        selling_price: Number(editPrice),
      });
      setEditingId(null);
      setListings(await fetchSellerListings());
      setNotice("Listing pricing updated.");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not update listing.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (item: SellerListingItem) => {
    setError(null);
    try {
      await updateSellerListing(item.id, { is_active: !item.is_active });
      setListings(await fetchSellerListings());
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not toggle listing status.");
    }
  };

  if (!sellerApproved) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-sm text-amber-900">
        <p className="font-semibold">Approved Seller Account Required</p>
        <p className="mt-1">
          Your seller onboarding status is currently{" "}
          <strong>{user?.seller?.onboarding_status ?? "not initialized"}</strong>. Only approved sellers can search the shared catalog, propose canonical products, and publish offers.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <Tag className="h-5 w-5 text-teal-700" />
            Seller Shared Catalog &amp; Offers
          </h1>
          <p className="text-xs text-slate-500">
            Attach offers to existing canonical variants first to avoid catalog duplicates.
          </p>
        </div>

        <div className="flex gap-1.5 rounded-lg border border-slate-200 bg-white p-1">
          <button
            type="button"
            onClick={() => setTab("listings")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "listings" ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            My Listings ({listings.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("attach")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "attach" ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            Attach Offer
          </button>
          <button
            type="button"
            onClick={() => setTab("propose")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "propose" ? "bg-teal-700 text-white" : "text-slate-600 hover:bg-slate-50"
            }`}
          >
            Propose Product
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
          {notice}
        </div>
      )}

      {loading ? (
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : tab === "listings" ? (
        <div className="space-y-3">
          {listings.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
              No seller listings yet. Use <strong>Attach Offer</strong> to list an approved catalog variant.
            </div>
          ) : (
            listings.map((item) => (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{item.product_title}</span>
                    <StatusBadge
                      variant={
                        item.approval_status === "approved"
                          ? "success"
                          : item.approval_status === "pending"
                          ? "warning"
                          : "neutral"
                      }
                      label={item.approval_status}
                    />
                    <StatusBadge
                      variant={item.is_active ? "success" : "neutral"}
                      label={item.is_active ? "Active" : "Paused"}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Variant: {item.variant_label} (SKU {item.variant_sku_code}) • Limits:{" "}
                    {item.min_order_qty}–{item.max_order_qty}
                  </p>
                  {item.rejection_reason && (
                    <p className="mt-1 text-xs text-rose-700">Moderation note: {item.rejection_reason}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {editingId === item.id ? (
                    <>
                      <input
                        type="number"
                        step="0.01"
                        value={editMrp}
                        onChange={(e) => setEditMrp(e.target.value)}
                        className="w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                        placeholder="MRP"
                      />
                      <input
                        type="number"
                        step="0.01"
                        value={editPrice}
                        onChange={(e) => setEditPrice(e.target.value)}
                        className="w-24 rounded border border-slate-300 px-2 py-1 text-xs"
                        placeholder="Price"
                      />
                      <button
                        type="button"
                        disabled={submitting}
                        onClick={() => void handleSaveEdit(item.id)}
                        className="rounded bg-teal-700 px-3 py-1 text-xs font-medium text-white"
                      >
                        Save
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="rounded border border-slate-300 px-2.5 py-1 text-xs"
                      >
                        Cancel
                      </button>
                    </>
                  ) : (
                    <>
                      <div className="text-right">
                        <div className="text-sm font-bold text-slate-900">&#8377;{item.selling_price}</div>
                        <div className="text-[11px] text-slate-400">MRP &#8377;{item.mrp}</div>
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingId(item.id);
                          setEditMrp(item.mrp);
                          setEditPrice(item.selling_price);
                        }}
                        className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Edit Price
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleToggleActive(item)}
                        className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        {item.is_active ? "Pause" : "Activate"}
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      ) : tab === "attach" ? (
        <div className="space-y-4">
          <form onSubmit={(e) => void handleCatalogSearch(e)} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search approved shared catalog products by title, brand, or SKU..."
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800"
            >
              Search
            </button>
          </form>

          {selectedVariantId && (
            <form
              onSubmit={(e) => void handleCreateOffer(e)}
              className="rounded-xl border border-teal-200 bg-teal-50 p-4 space-y-3"
            >
              <div className="flex items-center justify-between text-xs font-semibold text-teal-900">
                <span className="inline-flex items-center gap-1.5">
                  <Store className="h-4 w-4" />
                  Create Offer for Selected Variant
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedVariantId("")}
                  className="text-slate-600 underline"
                >
                  Cancel
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-4">
                <div>
                  <label className="block text-xs font-medium text-slate-700">MRP (&#8377;)</label>
                  <input
                    type="number"
                    step="0.01"
                    required
                    value={offerMrp}
                    onChange={(e) => setOfferMrp(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Selling Price (&#8377;)</label>
                  <input
                    type="number"
                    step="0.01"
                    required
                    value={offerPrice}
                    onChange={(e) => setOfferPrice(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Min Qty</label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={offerMinQty}
                    onChange={(e) => setOfferMinQty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-700">Max Qty</label>
                  <input
                    type="number"
                    min="1"
                    required
                    value={offerMaxQty}
                    onChange={(e) => setOfferMaxQty(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-medium text-white hover:bg-teal-800"
              >
                {submitting ? "Submitting..." : "Submit Seller Offer"}
              </button>
            </form>
          )}

          <div className="space-y-3">
            {catalogResults.length === 0 ? (
              <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-500">
                No approved shared catalog products matched. You can propose a new canonical product on the next tab.
              </div>
            ) : (
              catalogResults.map((prod) => (
                <div key={prod.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                  <div className="text-sm font-semibold text-slate-900">{prod.title}</div>
                  <div className="text-xs text-slate-500">
                    {prod.category_name} • HSN {prod.hsn_code} • GST {prod.gst_rate}%
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {prod.variants.map((v) => (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => setSelectedVariantId(v.id)}
                        className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs ${
                          selectedVariantId === v.id
                            ? "border-teal-700 bg-teal-50 font-medium text-teal-900"
                            : "border-slate-300 text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        <Plus className="h-3.5 w-3.5" />
                        {v.variant_label} ({v.sku_code})
                      </button>
                    ))}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      ) : (
        <form
          onSubmit={(e) => void handleProposeProduct(e)}
          className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4"
        >
          <h2 className="text-sm font-semibold text-slate-900">
            Propose New Canonical Catalog Product
          </h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Category *</label>
              <select
                required
                value={propCategoryId}
                onChange={(e) => {
                  const nextId = e.target.value;
                  setPropCategoryId(nextId);
                  const cat = categories.find((c) => c.id === nextId);
                  if (cat) setPropGst(cat.default_gst_rate);
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Origin District</label>
              <select
                value={propDistrictId}
                onChange={(e) => setPropDistrictId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Optional Tamil Nadu district</option>
                {districts.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Product Title *</label>
              <input
                type="text"
                required
                minLength={3}
                value={propTitle}
                onChange={(e) => setPropTitle(e.target.value)}
                placeholder="e.g. Erode GI Certified Organic Turmeric Powder"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Brand / GI Tag</label>
              <input
                type="text"
                value={propBrand}
                onChange={(e) => setPropBrand(e.target.value)}
                placeholder="e.g. Erode Turmeric GI"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-medium text-slate-700">HSN Code *</label>
                <input
                  type="text"
                  required
                  pattern="[0-9]{4,8}"
                  value={propHsn}
                  onChange={(e) => setPropHsn(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">GST % *</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  max="28"
                  required
                  value={propGst}
                  onChange={(e) => setPropGst(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Description *</label>
              <textarea
                rows={3}
                required
                minLength={10}
                value={propDescription}
                onChange={(e) => setPropDescription(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="border-t border-slate-100 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
              Initial Variant
            </h3>
            <div className="mt-2 grid gap-3 sm:grid-cols-5">
              <input
                type="text"
                required
                placeholder="SKU Code"
                value={varSku}
                onChange={(e) => setVarSku(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
              <input
                type="text"
                required
                placeholder="Variant Label"
                value={varLabel}
                onChange={(e) => setVarLabel(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
              <select
                value={varUom}
                onChange={(e) => setVarUom(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              >
                {["g", "kg", "ml", "l", "piece", "pack", "set", "meter"].map((u) => (
                  <option key={u} value={u}>
                    {u}
                  </option>
                ))}
              </select>
              <input
                type="number"
                step="0.001"
                min="0.001"
                required
                placeholder="Net Qty"
                value={varNetQty}
                onChange={(e) => setVarNetQty(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
              <input
                type="number"
                min="1"
                required
                placeholder="Weight (g)"
                value={varWeightGrams}
                onChange={(e) => setVarWeightGrams(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-2 text-xs"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-60"
          >
            {submitting ? "Submitting Proposal..." : "Submit Proposal for Moderation"}
          </button>
        </form>
      )}
    </div>
  );
}

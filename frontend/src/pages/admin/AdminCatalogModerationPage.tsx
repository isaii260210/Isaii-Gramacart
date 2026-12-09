import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Check, CheckSquare, Plus, X } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  approveSellerListing,
  createAdminCategory,
  fetchAdminCategories,
  fetchPendingCatalogProducts,
  fetchPendingSellerListings,
  moderateCatalogProduct,
  updateAdminCategory,
} from "../../services/catalogApi";
import type {
  CategoryItem,
  SellerCatalogProductSummary,
  SellerListingItem,
} from "../../types/catalog";

export function AdminCatalogModerationPage() {
  const [tab, setTab] = useState<"products" | "listings" | "categories">("products");
  const [pendingProducts, setPendingProducts] = useState<SellerCatalogProductSummary[]>([]);
  const [pendingListings, setPendingListings] = useState<SellerListingItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);

  const [newCatName, setNewCatName] = useState("");
  const [newCatDesc, setNewCatDesc] = useState("");
  const [newCatGst, setNewCatGst] = useState("5.00");
  const [newCatComm, setNewCatComm] = useState("8.00");

  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [prods, lsts, cats] = await Promise.all([
        fetchPendingCatalogProducts(),
        fetchPendingSellerListings(),
        fetchAdminCategories(),
      ]);
      setPendingProducts(prods);
      setPendingListings(lsts);
      setCategories(cats);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load admin moderation queues.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleModerateProduct = async (
    productId: string,
    decision: "approved" | "rejected"
  ) => {
    setError(null);
    try {
      await moderateCatalogProduct(productId, decision);
      setNotice(`Catalog product marked as ${decision}.`);
      setPendingProducts(await fetchPendingCatalogProducts());
    } catch (err) {
      setError((err as ApiErrorShape).message || "Product moderation failed.");
    }
  };

  const handleModerateListing = async (
    listingId: string,
    decision: "approved" | "rejected"
  ) => {
    setError(null);
    try {
      await approveSellerListing(listingId, decision);
      setNotice(`Seller listing marked as ${decision}.`);
      setPendingListings(await fetchPendingSellerListings());
    } catch (err) {
      setError((err as ApiErrorShape).message || "Listing approval failed.");
    }
  };

  const handleCreateCategory = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await createAdminCategory({
        name: newCatName,
        description: newCatDesc || undefined,
        default_gst_rate: Number(newCatGst),
        default_commission_rate: Number(newCatComm),
      });
      setNewCatName("");
      setNewCatDesc("");
      setNotice("Category created.");
      setCategories(await fetchAdminCategories());
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not create category.");
    }
  };

  const handleToggleCategory = async (cat: CategoryItem) => {
    setError(null);
    try {
      await updateAdminCategory(cat.id, { is_active: !cat.is_active });
      setCategories(await fetchAdminCategories());
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not update category.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <CheckSquare className="h-5 w-5 text-slate-800" />
            Catalog, Listings &amp; Categories Governance
          </h1>
          <p className="text-xs text-slate-500">
            Approve canonical product proposals, seller offers, and category tax defaults.
          </p>
        </div>

        <div className="flex gap-1.5 rounded-lg border border-slate-200 bg-white p-1">
          <button
            type="button"
            onClick={() => setTab("products")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "products" ? "bg-slate-800 text-white" : "text-slate-600"
            }`}
          >
            Pending Products ({pendingProducts.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("listings")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "listings" ? "bg-slate-800 text-white" : "text-slate-600"
            }`}
          >
            Pending Listings ({pendingListings.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("categories")}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === "categories" ? "bg-slate-800 text-white" : "text-slate-600"
            }`}
          >
            Categories ({categories.length})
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
      ) : tab === "products" ? (
        <div className="space-y-3">
          {pendingProducts.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No pending catalog product proposals in the queue.
            </div>
          ) : (
            pendingProducts.map((prod) => (
              <div
                key={prod.id}
                className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{prod.title}</span>
                    <StatusBadge variant="warning" label={prod.moderation_status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {prod.category_name} • HSN {prod.hsn_code} • GST {prod.gst_rate}% •{" "}
                    {prod.variants.map((v) => `${v.variant_label} (${v.sku_code})`).join(", ")}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleModerateProduct(prod.id, "approved")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleModerateProduct(prod.id, "rejected")}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                  >
                    <X className="h-3.5 w-3.5" />
                    Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      ) : tab === "listings" ? (
        <div className="space-y-3">
          {pendingListings.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No pending seller listings awaiting review.
            </div>
          ) : (
            pendingListings.map((lst) => (
              <div
                key={lst.id}
                className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{lst.product_title}</span>
                    <StatusBadge variant="warning" label={lst.approval_status} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Seller: {lst.seller_business_name} • {lst.variant_label} • Selling &#8377;
                    {lst.selling_price} (MRP &#8377;{lst.mrp})
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleModerateListing(lst.id, "approved")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Approve Offer
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleModerateListing(lst.id, "rejected")}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                  >
                    <X className="h-3.5 w-3.5" />
                    Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <form
            onSubmit={(e) => void handleCreateCategory(e)}
            className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:grid-cols-5"
          >
            <input
              type="text"
              required
              placeholder="Category Name"
              value={newCatName}
              onChange={(e) => setNewCatName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
            <input
              type="text"
              placeholder="Description"
              value={newCatDesc}
              onChange={(e) => setNewCatDesc(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs sm:col-span-2"
            />
            <div className="flex gap-2">
              <input
                type="number"
                step="0.01"
                value={newCatGst}
                onChange={(e) => setNewCatGst(e.target.value)}
                placeholder="GST%"
                className="w-20 rounded-lg border border-slate-300 px-2 py-1.5 text-xs"
              />
              <input
                type="number"
                step="0.01"
                value={newCatComm}
                onChange={(e) => setNewCatComm(e.target.value)}
                placeholder="Comm%"
                className="w-20 rounded-lg border border-slate-300 px-2 py-1.5 text-xs"
              />
            </div>
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-900"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Category
            </button>
          </form>

          <div className="space-y-2">
            {categories.map((cat) => (
              <div
                key={cat.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">{cat.name}</span>
                    <StatusBadge
                      variant={cat.is_active ? "success" : "neutral"}
                      label={cat.is_active ? "Active" : "Inactive"}
                    />
                  </div>
                  <p className="text-xs text-slate-500">
                    Slug: {cat.slug} • Default GST {cat.default_gst_rate}% • Commission{" "}
                    {cat.default_commission_rate}%
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleToggleCategory(cat)}
                  className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  {cat.is_active ? "Deactivate" : "Activate"}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

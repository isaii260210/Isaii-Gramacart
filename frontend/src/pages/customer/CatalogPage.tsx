import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Filter, Package, Search, ShoppingBag, Star, Tag } from "lucide-react";
import { usePincode } from "../../app/PincodeContext";
import { PincodeBanner } from "../../components/PincodeBanner";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchCategories, fetchStorefrontProducts } from "../../services/catalogApi";
import { fetchDistricts, fetchStates } from "../../services/geographyApi";
import type { CategoryItem, StorefrontProductCard } from "../../types/catalog";
import type { DistrictItem } from "../../types/geography";

export function CatalogPage() {
  const { pincode } = usePincode();

  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [districts, setDistricts] = useState<DistrictItem[]>([]);

  const [searchInput, setSearchInput] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [selectedCategoryId, setSelectedCategoryId] = useState<string>("");
  const [selectedDistrictId, setSelectedDistrictId] = useState<string>("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [sort, setSort] = useState<"relevance" | "price_asc" | "price_desc" | "rating">("relevance");
  const [page, setPage] = useState(1);

  const [products, setProducts] = useState<StorefrontProductCard[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadFilters = async () => {
      try {
        const [cats, statesRes] = await Promise.all([fetchCategories(), fetchStates(true)]);
        setCategories(cats);
        const activeState = statesRes.items[0];
        if (activeState) {
          const distRes = await fetchDistricts(activeState.id);
          setDistricts(distRes.items);
        }
      } catch {
        // Storefront product error banner handles API failures cleanly.
      }
    };
    void loadFilters();
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchStorefrontProducts({
        q: appliedQuery || undefined,
        category_id: selectedCategoryId || undefined,
        district_id: selectedDistrictId || undefined,
        min_price: minPrice ? Number(minPrice) : undefined,
        max_price: maxPrice ? Number(maxPrice) : undefined,
        in_stock_only: inStockOnly,
        pincode: pincode || undefined,
        sort,
        page,
        page_size: 12,
      });
      setProducts(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to load storefront products.");
      setProducts([]);
    } finally {
      setLoading(false);
    }
  }, [
    appliedQuery,
    selectedCategoryId,
    selectedDistrictId,
    minPrice,
    maxPrice,
    inStockOnly,
    pincode,
    sort,
    page,
  ]);

  useEffect(() => {
    void loadProducts();
  }, [loadProducts]);

  const handleSearchSubmit = (e: FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedQuery(searchInput.trim());
  };

  return (
    <div className="space-y-5">
      <PincodeBanner />

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
              <ShoppingBag className="h-5 w-5 text-emerald-700" />
              GramaKart Shared Marketplace Catalog
            </h1>
            <p className="mt-0.5 text-xs text-slate-500">
              Canonical rural products with multi-seller offer comparison and live hub stock.
            </p>
          </div>

          <form onSubmit={handleSearchSubmit} className="flex w-full max-w-md gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search turmeric, millet, oil, GI tag, SKU..."
                className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-emerald-600 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
            >
              Search
            </button>
          </form>
        </div>

        {/* Category filter pills */}
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => {
              setSelectedCategoryId("");
              setPage(1);
            }}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
              selectedCategoryId === ""
                ? "bg-emerald-700 text-white"
                : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
            }`}
          >
            All Categories
          </button>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => {
                setSelectedCategoryId(cat.id);
                setPage(1);
              }}
              className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                selectedCategoryId === cat.id
                  ? "bg-emerald-700 text-white"
                  : "border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
              }`}
            >
              {cat.name}
            </button>
          ))}
        </div>

        {/* Secondary filter bar */}
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
            <Filter className="h-3.5 w-3.5" />
            Filters:
          </div>

          <select
            value={selectedDistrictId}
            onChange={(e) => {
              setSelectedDistrictId(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-700"
          >
            <option value="">All Origin Districts</option>
            {districts.map((dist) => (
              <option key={dist.id} value={dist.id}>
                {dist.name}
              </option>
            ))}
          </select>

          <input
            type="number"
            min="0"
            value={minPrice}
            onChange={(e) => {
              setMinPrice(e.target.value);
              setPage(1);
            }}
            placeholder="Min ₹"
            className="w-24 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
          />
          <input
            type="number"
            min="0"
            value={maxPrice}
            onChange={(e) => {
              setMaxPrice(e.target.value);
              setPage(1);
            }}
            placeholder="Max ₹"
            className="w-24 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
          />

          <label className="flex items-center gap-1.5 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => {
                setInStockOnly(e.target.checked);
                setPage(1);
              }}
              className="rounded border-slate-300 text-emerald-700"
            />
            In stock only
          </label>

          <select
            value={sort}
            onChange={(e) => {
              setSort(e.target.value as typeof sort);
              setPage(1);
            }}
            className="ml-auto rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-700"
          >
            <option value="relevance">Sort: Relevance</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="rating">Customer Rating</option>
          </select>
        </div>
      </section>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-56 animate-pulse rounded-xl border border-slate-200 bg-white p-5" />
          ))}
        </div>
      ) : products.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center shadow-xs">
          <Package className="mx-auto h-8 w-8 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">No Matching Products Found</h2>
          <p className="mt-1 text-sm text-slate-600">
            No approved catalog products matched your filters yet. Sellers can propose products under Seller ERP and Admins can approve them under Catalog Moderation.
          </p>
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              Showing {products.length} of {total} approved product(s)
            </span>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {products.map((product) => (
              <Link
                key={product.id}
                to={`/catalog/${product.slug}`}
                className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition-all hover:border-emerald-400 hover:shadow-sm"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
                      <Tag className="h-3 w-3" />
                      {product.category_name}
                    </span>
                    {product.total_available_qty > 0 ? (
                      <StatusBadge variant="success" label={`In Stock (${product.total_available_qty})`} />
                    ) : (
                      <StatusBadge variant="neutral" label="Stock: 0 units" />
                    )}
                  </div>

                  <h2 className="mt-3 text-base font-semibold text-slate-900 group-hover:text-emerald-700">
                    {product.title}
                  </h2>

                  <div className="mt-1.5 flex flex-wrap gap-2 text-xs text-slate-500">
                    {product.brand_or_gi_tag && <span>GI / Brand: {product.brand_or_gi_tag}</span>}
                    {product.origin_district_name && <span>• Origin: {product.origin_district_name}</span>}
                  </div>
                </div>

                <div className="mt-4 border-t border-slate-100 pt-3">
                  <div className="flex items-baseline justify-between gap-2">
                    {product.lowest_price ? (
                      <div>
                        <span className="text-lg font-bold text-slate-900">
                          &#8377;{product.lowest_price}
                        </span>
                        {product.highest_mrp && Number(product.highest_mrp) > Number(product.lowest_price) && (
                          <span className="ml-2 text-xs text-slate-400 line-through">
                            &#8377;{product.highest_mrp}
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-xs font-medium text-slate-500">
                        No approved seller offers yet
                      </span>
                    )}

                    {product.average_rating !== null && (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-600">
                        <Star className="h-3.5 w-3.5 fill-current" />
                        {product.average_rating} ({product.review_count})
                      </span>
                    )}
                  </div>

                  <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
                    <span>
                      {product.variant_count} variant(s) • {product.offer_count} active offer(s)
                    </span>
                    {product.estimated_delivery_days && (
                      <span className="font-medium text-emerald-700">
                        Est. {product.estimated_delivery_days}d delivery
                      </span>
                    )}
                  </div>
                </div>
              </Link>
            ))}
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-2 pt-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-xs text-slate-600">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

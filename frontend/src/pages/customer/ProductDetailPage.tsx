import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Package,
  ShoppingCart,
  Star,
  Store,
  Truck,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { usePincode } from "../../app/PincodeContext";
import { PincodeBanner } from "../../components/PincodeBanner";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { addCartItem } from "../../services/cartApi";
import { fetchProductDetail, fetchProductReviews } from "../../services/catalogApi";
import type { ProductDetailResponse, ProductReviewItem } from "../../types/catalog";

export function ProductDetailPage() {
  const { productIdOrSlug } = useParams<{ productIdOrSlug: string }>();
  const navigate = useNavigate();
  const { isAuthenticated, hasRole } = useAuth();
  const { pincode } = usePincode();

  const [product, setProduct] = useState<ProductDetailResponse | null>(null);
  const [selectedVariantId, setSelectedVariantId] = useState<string>("");
  const [reviews, setReviews] = useState<ProductReviewItem[]>([]);
  const [quantities, setQuantities] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [addingListingId, setAddingListingId] = useState<string | null>(null);
  const [cartNotice, setCartNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!productIdOrSlug) return;
    setLoading(true);
    setError(null);
    try {
      const detail = await fetchProductDetail(productIdOrSlug, pincode || undefined);
      setProduct(detail);
      setSelectedVariantId((prev) =>
        detail.variants.some((v) => v.id === prev) ? prev : detail.variants[0]?.id || ""
      );
      const revRes = await fetchProductReviews(detail.id, 1);
      setReviews(revRes.items);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to load product details.");
      setProduct(null);
    } finally {
      setLoading(false);
    }
  }, [productIdOrSlug, pincode]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const activeVariant = product?.variants.find((v) => v.id === selectedVariantId) ?? product?.variants[0];

  const handleAddToCart = async (listingId: string, minQty: number) => {
    if (!isAuthenticated) {
      navigate("/login", { state: { from: `/catalog/${productIdOrSlug}` } });
      return;
    }
    if (!hasRole("customer")) {
      setError("A customer role is required to add items to cart.");
      return;
    }
    const qty = quantities[listingId] ?? minQty;
    setAddingListingId(listingId);
    setError(null);
    setCartNotice(null);
    try {
      const updated = await addCartItem(listingId, qty, pincode || undefined);
      setCartNotice(
        `Added to cart. Cart now holds ${updated.total_quantity} item(s) (Subtotal ₹${updated.subtotal_amount}).`
      );
    } catch (err) {
      setError((err as ApiErrorShape).message || "Could not add item to cart.");
    } finally {
      setAddingListingId(null);
    }
  };

  if (loading) {
    return <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white p-6" />;
  }

  if (!product) {
    return (
      <div className="space-y-4">
        <Link
          to="/catalog"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Catalog
        </Link>
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
          {error || "Catalog product not found."}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to="/catalog"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-emerald-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Shared Catalog
        </Link>
        <Link
          to="/cart"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <ShoppingCart className="h-3.5 w-3.5 text-emerald-700" />
          Go to Cart
        </Link>
      </div>

      <PincodeBanner />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {cartNotice && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900">
          <span className="inline-flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            {cartNotice}
          </span>
          <Link to="/cart" className="font-semibold text-emerald-800 underline">
            View Cart
          </Link>
        </div>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <span className="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
            {product.category_name}
          </span>
          {product.brand_or_gi_tag && <span>• {product.brand_or_gi_tag}</span>}
          {product.origin_district_name && <span>• Origin: {product.origin_district_name}</span>}
          <span>• HSN {product.hsn_code}</span>
          <span>• GST {product.gst_rate}%</span>
        </div>

        <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
          <h1 className="text-2xl font-bold text-slate-900">{product.title}</h1>
          {product.average_rating !== null && (
            <div className="inline-flex items-center gap-1.5 rounded-lg bg-amber-50 px-3 py-1.5 text-sm font-semibold text-amber-700">
              <Star className="h-4 w-4 fill-current" />
              {product.average_rating} ({product.review_count} reviews)
            </div>
          )}
        </div>

        <p className="mt-3 whitespace-pre-line text-sm leading-relaxed text-slate-600">
          {product.description}
        </p>

        {/* Variant selector */}
        <div className="mt-6 border-t border-slate-100 pt-5">
          <h2 className="text-sm font-semibold text-slate-900">Select Pack / Variant</h2>
          <div className="mt-2.5 flex flex-wrap gap-2">
            {product.variants.map((v) => (
              <button
                key={v.id}
                type="button"
                onClick={() => setSelectedVariantId(v.id)}
                className={`rounded-lg border px-3.5 py-2 text-left text-xs transition-colors ${
                  activeVariant?.id === v.id
                    ? "border-emerald-700 bg-emerald-50 text-emerald-900"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <div className="font-semibold">{v.variant_label}</div>
                <div className="text-[11px] text-slate-500">
                  SKU: {v.sku_code} • {v.net_quantity} {v.unit_of_measure} ({v.offers.length} offer
                  {v.offers.length === 1 ? "" : "s"})
                </div>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Offer comparison section */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Store className="h-4 w-4 text-emerald-700" />
              Seller Offers Comparison {activeVariant ? `— ${activeVariant.variant_label}` : ""}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Compare verified producer offers for the exact same canonical variant.
            </p>
          </div>
        </div>

        {!activeVariant || activeVariant.offers.length === 0 ? (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600">
            <Package className="mx-auto h-6 w-6 text-slate-400" />
            <p className="mt-2">No approved active seller offers exist for this variant yet.</p>
          </div>
        ) : (
          <div className="mt-4 space-y-3">
            {activeVariant.offers.map((offer) => {
              const qty = quantities[offer.listing_id] ?? offer.min_order_qty;
              const savings = Number(offer.mrp) - Number(offer.selling_price);
              return (
                <div
                  key={offer.listing_id}
                  className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-center"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-900">{offer.seller_name}</span>
                      {offer.seller_district && (
                        <StatusBadge variant="neutral" label={offer.seller_district} />
                      )}
                      {offer.available_qty > 0 ? (
                        <StatusBadge
                          variant="success"
                          label={`Available: ${offer.available_qty} units`}
                        />
                      ) : (
                        <StatusBadge variant="warning" label="Warehouse stock: 0 units" />
                      )}
                    </div>

                    <div className="mt-2 flex flex-wrap items-baseline gap-2.5">
                      <span className="text-xl font-bold text-slate-900">
                        &#8377;{offer.selling_price}
                      </span>
                      {savings > 0 && (
                        <>
                          <span className="text-xs text-slate-400 line-through">
                            MRP &#8377;{offer.mrp}
                          </span>
                          <span className="text-xs font-medium text-emerald-700">
                            Save &#8377;{savings.toFixed(2)}
                          </span>
                        </>
                      )}
                    </div>

                    <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500">
                      <span>
                        Order limits: {offer.min_order_qty}–{offer.max_order_qty}
                      </span>
                      {offer.estimated_delivery_days !== null && (
                        <span className="inline-flex items-center gap-1 text-emerald-700">
                          <Truck className="h-3.5 w-3.5" />
                          Est. {offer.estimated_delivery_days} day(s) delivery
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <input
                      type="number"
                      min={offer.min_order_qty}
                      max={offer.max_order_qty}
                      value={qty}
                      onChange={(e) =>
                        setQuantities((prev) => ({
                          ...prev,
                          [offer.listing_id]: Math.max(1, Number(e.target.value) || 1),
                        }))
                      }
                      className="w-20 rounded-lg border border-slate-300 px-2.5 py-2 text-sm text-center"
                    />
                    <button
                      type="button"
                      disabled={addingListingId === offer.listing_id}
                      onClick={() => void handleAddToCart(offer.listing_id, offer.min_order_qty)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
                    >
                      <ShoppingCart className="h-4 w-4" />
                      {addingListingId === offer.listing_id ? "Adding..." : "Add to Cart"}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Customer Reviews */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h2 className="text-base font-semibold text-slate-900">Verified Customer Reviews</h2>
        {reviews.length === 0 ? (
          <p className="mt-2 text-sm text-slate-500">
            No customer reviews have been published for this product yet.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {reviews.map((rev) => (
              <div key={rev.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="inline-flex items-center gap-1 font-semibold text-amber-600">
                    <Star className="h-3.5 w-3.5 fill-current" />
                    {rev.rating} / 5
                  </span>
                  <span className="text-slate-400">
                    {new Date(rev.created_at).toLocaleDateString()}
                  </span>
                </div>
                {rev.title && <p className="mt-1 text-sm font-medium text-slate-900">{rev.title}</p>}
                {rev.comment && <p className="mt-1 text-xs text-slate-600">{rev.comment}</p>}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

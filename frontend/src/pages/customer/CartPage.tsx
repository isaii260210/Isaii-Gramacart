import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Minus, Plus, ShoppingCart, Trash2 } from "lucide-react";
import { usePincode } from "../../app/PincodeContext";
import { PincodeBanner } from "../../components/PincodeBanner";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  clearCart,
  fetchCart,
  removeCartItem,
  updateCartItem,
} from "../../services/cartApi";
import type { CartResponse } from "../../types/cart";

export function CartPage() {
  const { pincode } = usePincode();
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [mutatingId, setMutatingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCart = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchCart(pincode || undefined);
      setCart(data);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to load shopping cart.");
    } finally {
      setLoading(false);
    }
  }, [pincode]);

  useEffect(() => {
    void loadCart();
  }, [loadCart]);

  const handleQtyChange = async (itemId: string, nextQty: number) => {
    setMutatingId(itemId);
    setError(null);
    try {
      const data = await updateCartItem(itemId, nextQty, pincode || undefined);
      setCart(data);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to update cart item quantity.");
    } finally {
      setMutatingId(null);
    }
  };

  const handleRemove = async (itemId: string) => {
    setMutatingId(itemId);
    setError(null);
    try {
      const data = await removeCartItem(itemId, pincode || undefined);
      setCart(data);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to remove item.");
    } finally {
      setMutatingId(null);
    }
  };

  const handleClear = async () => {
    setMutatingId("CLEAR");
    setError(null);
    try {
      const data = await clearCart();
      setCart(data);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to clear cart.");
    } finally {
      setMutatingId(null);
    }
  };

  return (
    <div className="space-y-5">
      <PincodeBanner />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <ShoppingCart className="h-5 w-5 text-emerald-700" />
            Your Shopping Cart
          </h1>
          <p className="text-xs text-slate-500">
            Server-priced multi-seller cart with live GST estimates and warehouse stock checks.
          </p>
        </div>
        {cart && cart.items.length > 0 && (
          <button
            type="button"
            disabled={mutatingId === "CLEAR"}
            onClick={() => void handleClear()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear Cart
          </button>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {cart && cart.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-4 w-4 text-amber-700" />
            Cart Availability Notices
          </div>
          <ul className="mt-1.5 list-disc space-y-1 pl-5">
            {cart.warnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {loading ? (
        <div className="h-48 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : !cart || cart.items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center shadow-xs">
          <ShoppingCart className="mx-auto h-8 w-8 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">Your cart is empty</h2>
          <p className="mt-1 text-sm text-slate-600">
            Browse verified rural products and compare seller offers in the Shared Catalog.
          </p>
          <Link
            to="/catalog"
            className="mt-4 inline-flex items-center rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
          >
            Browse Shared Catalog
          </Link>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            {cart.items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center"
              >
                <div>
                  <Link
                    to={`/catalog/${item.product_slug}`}
                    className="text-sm font-semibold text-slate-900 hover:text-emerald-700"
                  >
                    {item.product_title}
                  </Link>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {item.variant_label} • SKU {item.sku_code} • Sold by{" "}
                    <span className="font-medium text-slate-700">{item.seller_name}</span>
                  </p>

                  <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-semibold text-slate-900">&#8377;{item.unit_price} / unit</span>
                    <span className="text-slate-400">• GST {item.gst_rate}%</span>
                    <StatusBadge
                      variant={item.is_available ? "success" : "warning"}
                      label={
                        item.is_available
                          ? `In stock (${item.available_qty})`
                          : `Available: ${item.available_qty}`
                      }
                    />
                  </div>
                  {item.warning && (
                    <p className="mt-1.5 text-xs text-amber-700">{item.warning}</p>
                  )}
                </div>

                <div className="flex items-center gap-4">
                  <div className="flex items-center rounded-lg border border-slate-300">
                    <button
                      type="button"
                      disabled={mutatingId === item.id || item.quantity <= item.min_order_qty}
                      onClick={() => void handleQtyChange(item.id, item.quantity - 1)}
                      className="px-2.5 py-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                    >
                      <Minus className="h-3.5 w-3.5" />
                    </button>
                    <span className="w-8 text-center text-sm font-medium">{item.quantity}</span>
                    <button
                      type="button"
                      disabled={mutatingId === item.id || item.quantity >= item.max_order_qty}
                      onClick={() => void handleQtyChange(item.id, item.quantity + 1)}
                      className="px-2.5 py-1.5 text-slate-600 hover:bg-slate-50 disabled:opacity-40"
                    >
                      <Plus className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="text-right">
                    <div className="text-sm font-bold text-slate-900">
                      &#8377;{item.line_subtotal}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      +&#8377;{item.line_estimated_gst} GST
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={mutatingId === item.id}
                    onClick={() => void handleRemove(item.id)}
                    aria-label="Remove item"
                    className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <aside className="h-fit rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Order Summary</h2>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between text-slate-600">
                <dt>Subtotal ({cart.total_quantity} items)</dt>
                <dd className="font-medium text-slate-900">&#8377;{cart.subtotal_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>Estimated GST</dt>
                <dd className="font-medium text-slate-900">&#8377;{cart.estimated_tax_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>Shipping Estimate</dt>
                <dd className="font-medium text-slate-900">
                  {cart.serviceability?.is_serviceable && cart.serviceability.estimated_shipping_fee
                    ? `₹${cart.serviceability.estimated_shipping_fee}`
                    : "Check PIN above"}
                </dd>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2.5 text-base font-bold text-slate-900">
                <dt>Estimated Total</dt>
                <dd>&#8377;{cart.estimated_total_amount}</dd>
              </div>
            </dl>

            <Link
              to="/checkout"
              className="mt-5 flex w-full items-center justify-center rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-800"
            >
              Proceed to Checkout
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}

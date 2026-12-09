import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  CreditCard,
  MapPin,
  Plus,
  ShieldCheck,
} from "lucide-react";
import { usePincode } from "../../app/PincodeContext";
import { AddressFormCard } from "../../components/AddressFormCard";
import { PincodeBanner } from "../../components/PincodeBanner";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchMyAddresses } from "../../services/authApi";
import { fetchCart } from "../../services/cartApi";
import { submitCheckout } from "../../services/ordersApi";
import type { UserAddress } from "../../types/auth";
import type { CartResponse } from "../../types/cart";

function createIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `gk-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

export function CheckoutPage() {
  const navigate = useNavigate();
  const { pincode } = usePincode();

  const [cart, setCart] = useState<CartResponse | null>(null);
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [showAddressForm, setShowAddressForm] = useState(false);
  const [idempotencyKey, setIdempotencyKey] = useState(() => createIdempotencyKey());

  const [loading, setLoading] = useState(true);
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadCheckoutData = useCallback(
    async (options?: { preserveError?: boolean }) => {
      setLoading(true);
      if (!options?.preserveError) {
        setError(null);
      }
      try {
        const [cartData, addrList] = await Promise.all([
          fetchCart(pincode || undefined),
          fetchMyAddresses(),
        ]);
        setCart(cartData);
        setAddresses(addrList);
        const def = addrList.find((a) => a.is_default) ?? addrList[0];
        if (def) {
          setSelectedAddressId((prev) => prev || def.id);
        } else {
          setShowAddressForm(true);
        }
      } catch (err) {
        setError((err as ApiErrorShape).message || "Unable to load checkout.");
      } finally {
        setLoading(false);
      }
    },
    [pincode]
  );

  useEffect(() => {
    void loadCheckoutData();
  }, [loadCheckoutData]);

  const handlePlaceOrder = async () => {
    if (!selectedAddressId) {
      setError("Please select or create a delivery address before placing your order.");
      return;
    }
    setPlacing(true);
    setError(null);
    try {
      const result = await submitCheckout({
        address_id: selectedAddressId,
        payment_provider: "upi_mock",
        idempotencyKey,
      });
      navigate(`/orders/${result.order_id}?justPlaced=1`, { replace: true });
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      setError(apiErr.message || "Checkout failed. Your cart items have not been modified.");
      // Rotate key only when server explicitly rejected on 4xx validation/stock; preserve key across timeouts/5xx
      if (apiErr.status && apiErr.status >= 400 && apiErr.status < 500) {
        setIdempotencyKey(createIdempotencyKey());
      }
      await loadCheckoutData({ preserveError: true });
    } finally {
      setPlacing(false);
    }
  };

  return (
    <div className="space-y-5">
      <PincodeBanner />

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Link
            to="/cart"
            className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Shopping Cart
          </Link>
          <h1 className="mt-1 text-xl font-bold text-slate-900">Secure Checkout</h1>
          <p className="text-xs text-slate-500">
            All unit prices, GST, shipping charges, and pickable stock allocations are validated on
            the server before reservation.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="h-56 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : !cart || cart.items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
          <p className="text-sm text-slate-600">Your cart is empty.</p>
          <Link
            to="/catalog"
            className="mt-3 inline-flex rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white"
          >
            Browse Catalog
          </Link>
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-5 lg:col-span-2">
            {/* Step 1: Delivery Address */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                  <MapPin className="h-4 w-4 text-emerald-700" />
                  1. Delivery Address
                </h2>
                <button
                  type="button"
                  onClick={() => setShowAddressForm((v) => !v)}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:underline"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add New Address
                </button>
              </div>

              {showAddressForm && (
                <div className="mt-3">
                  <AddressFormCard
                    onCancel={addresses.length > 0 ? () => setShowAddressForm(false) : undefined}
                    onCreated={(created) => {
                      setShowAddressForm(false);
                      setSelectedAddressId(created.id);
                      void loadCheckoutData();
                    }}
                  />
                </div>
              )}

              {addresses.length > 0 && (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {addresses.map((addr) => {
                    const active = selectedAddressId === addr.id;
                    return (
                      <label
                        key={addr.id}
                        className={`cursor-pointer rounded-lg border p-3.5 text-sm transition ${
                          active
                            ? "border-emerald-600 bg-emerald-50/50 ring-1 ring-emerald-600"
                            : "border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        <div className="flex items-start gap-2.5">
                          <input
                            type="radio"
                            name="deliveryAddress"
                            checked={active}
                            onChange={() => setSelectedAddressId(addr.id)}
                            className="mt-1"
                          />
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-semibold text-slate-900">{addr.label}</span>
                              {addr.is_default && (
                                <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-medium text-emerald-800">
                                  Default
                                </span>
                              )}
                            </div>
                            <p className="mt-0.5 text-xs font-medium text-slate-800">
                              {addr.recipient_name}
                            </p>
                            <p className="text-xs text-slate-600">
                              {addr.address_line1}
                              {addr.address_line2 ? `, ${addr.address_line2}` : ""}
                            </p>
                            <p className="text-xs text-slate-500">
                              {addr.city_or_village} • {addr.recipient_phone}
                            </p>
                          </div>
                        </div>
                      </label>
                    );
                  })}
                </div>
              )}
            </section>

            {/* Step 2: Payment Method (Simulated UPI Only, COD Disabled) */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <CreditCard className="h-4 w-4 text-emerald-700" />
                2. Payment Method
              </h2>
              <div className="mt-3 space-y-2">
                <div className="flex items-center justify-between rounded-lg border border-emerald-600 bg-emerald-50/50 p-3.5">
                  <div className="flex items-center gap-2.5">
                    <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        Simulated UPI / Sandbox Checkout (`upi_mock`)
                      </p>
                      <p className="text-xs text-slate-600">
                        Stock will be reserved for 15 minutes until payment confirmation on the next
                        step.
                      </p>
                    </div>
                  </div>
                </div>
                <p className="text-xs text-slate-500">
                  Cash on Delivery (COD) is disabled in current marketplace configuration.
                </p>
              </div>
            </section>

            {/* Step 3: Item Review */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">
                3. Order Items ({cart.total_quantity})
              </h2>
              {cart.warnings.length > 0 && (
                <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <p className="flex items-center gap-1.5 font-semibold">
                    <AlertTriangle className="h-4 w-4" />
                    Pre-check warning
                  </p>
                  <ul className="mt-1 list-disc pl-5">
                    {cart.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="mt-3 divide-y divide-slate-100">
                {cart.items.map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm"
                  >
                    <div>
                      <p className="font-medium text-slate-900">
                        {item.product_title} ({item.variant_label})
                      </p>
                      <p className="text-xs text-slate-500">
                        Seller: {item.seller_name} • Qty: {item.quantity} × &#8377;{item.unit_price}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-slate-900">&#8377;{item.line_subtotal}</p>
                      <p className="text-[11px] text-slate-400">
                        +&#8377;{item.line_estimated_gst} GST ({item.gst_rate}%)
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <aside className="h-fit rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Checkout Total</h2>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between text-slate-600">
                <dt>Subtotal</dt>
                <dd className="font-medium text-slate-900">&#8377;{cart.subtotal_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>Tax (GST)</dt>
                <dd className="font-medium text-slate-900">&#8377;{cart.estimated_tax_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>Shipping Estimate</dt>
                <dd className="font-medium text-slate-900">
                  {cart.serviceability?.estimated_shipping_fee
                    ? `₹${cart.serviceability.estimated_shipping_fee}`
                    : "Computed at order"}
                </dd>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2.5 text-base font-bold text-slate-900">
                <dt>Total Payable</dt>
                <dd>&#8377;{cart.estimated_total_amount}</dd>
              </div>
            </dl>

            <button
              type="button"
              disabled={placing || !selectedAddressId}
              onClick={() => void handlePlaceOrder()}
              className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              <ShieldCheck className="h-4 w-4" />
              {placing ? "Reserving Stock..." : "Place Order & Reserve Stock"}
            </button>
          </aside>
        </div>
      )}
    </div>
  );
}

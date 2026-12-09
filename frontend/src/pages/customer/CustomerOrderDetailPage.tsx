import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  ArrowLeft,
  CheckCircle2,
  Clock,
  CreditCard,
  Package,
  RefreshCw,
  ShieldAlert,
  Truck,
  XCircle,
} from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  cancelMyOrder,
  confirmSimulatedPayment,
  fetchMyOrderDetail,
} from "../../services/ordersApi";
import type { OrderDetail } from "../../types/orders";

export function CustomerOrderDetailPage() {
  const { orderId } = useParams<{ orderId: string }>();
  const [searchParams] = useSearchParams();
  const justPlaced = searchParams.get("justPlaced") === "1";

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadOrder = useCallback(async () => {
    if (!orderId) return;
    setLoading(true);
    setError(null);
    try {
      setOrder(await fetchMyOrderDetail(orderId));
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to fetch order details.");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    void loadOrder();
  }, [loadOrder]);

  const handlePaymentAction = async (outcome: "succeeded" | "failed") => {
    if (!order) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await confirmSimulatedPayment(order.id, {
        outcome,
        payment_method: "upi",
      });
      setOrder(updated);
      setNotice(
        outcome === "succeeded"
          ? "Simulated UPI payment captured! Your order is confirmed and sent to warehouse picking."
          : "Simulated payment marked failed. Reserved inventory has been released."
      );
    } catch (err) {
      setError((err as ApiErrorShape).message || "Payment update failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleCancelOrder = async () => {
    if (!order) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await cancelMyOrder(order.id, "Cancelled by customer before dispatch.");
      setOrder(updated);
      setNotice("Order cancelled and reserved stock released.");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to cancel order.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-white" />;
  }

  if (!order) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700">
        {error || "Order not found."}
      </div>
    );
  }

  const canPay = order.status === "pending_payment" && order.payment_status !== "paid";
  const canCancel =
    ["pending_payment", "confirmed", "processing"].includes(order.status) &&
    !order.shipments.some((s) =>
      ["dispatched", "in_transit", "out_for_delivery", "delivered"].includes(s.status)
    );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to="/orders"
            className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to My Orders
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2.5">
            <h1 className="font-mono text-xl font-bold text-slate-900">{order.order_number}</h1>
            <StatusBadge
              variant={
                order.status === "confirmed" || order.status === "shipped"
                  ? "success"
                  : order.status === "pending_payment" || order.status === "processing"
                    ? "warning"
                    : "neutral"
              }
              label={order.status}
            />
            <StatusBadge
              variant={order.payment_status === "paid" ? "success" : "neutral"}
              label={`Payment: ${order.payment_status}`}
            />
          </div>
        </div>

        <button
          type="button"
          onClick={() => void loadOrder()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {justPlaced && canPay && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <p className="flex items-center gap-2 font-semibold">
            <Clock className="h-4 w-4 text-emerald-700" />
            Order placed and stock reserved! Complete simulated payment below to queue warehouse
            picking.
          </p>
        </div>
      )}

      {notice && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice}</span>
        </div>
      )}
      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {canPay && (
        <section className="rounded-xl border border-amber-300 bg-amber-50/70 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
                <CreditCard className="h-4 w-4 text-amber-700" />
                Complete Simulated Payment (&#8377;{order.total_amount})
              </h2>
              <p className="mt-1 text-xs text-slate-700">
                Provider: <span className="font-mono">{order.payment?.payment_provider}</span> •
                Reference:{" "}
                <span className="font-mono">{order.payment?.provider_order_id || "pending"}</span>
                {order.reservation_expires_at
                  ? ` • Stock held until ${new Date(order.reservation_expires_at).toLocaleTimeString()}`
                  : ""}
              </p>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void handlePaymentAction("succeeded")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
              >
                <CheckCircle2 className="h-4 w-4" />
                {busy ? "Processing..." : "Confirm Simulated UPI Payment"}
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handlePaymentAction("failed")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-300 bg-white px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
              >
                <XCircle className="h-4 w-4" />
                Simulate Payment Failed
              </button>
            </div>
          </div>
        </section>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          {/* Items */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Package className="h-4 w-4 text-emerald-700" />
              Order Items
            </h2>
            <div className="mt-3 divide-y divide-slate-100">
              {order.items.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm"
                >
                  <div>
                    <p className="font-semibold text-slate-900">
                      {item.product_title_snapshot} ({item.variant_label_snapshot})
                    </p>
                    <p className="text-xs text-slate-500">
                      SKU: <span className="font-mono">{item.sku_snapshot}</span> • Seller:{" "}
                      {item.seller_name_snapshot} • Status:{" "}
                      <span className="font-medium text-slate-700">{item.fulfilment_status}</span>
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-semibold text-slate-900">
                      {item.quantity} × &#8377;{item.unit_price_snapshot} = &#8377;
                      {item.line_total}
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Includes &#8377;{item.tax_amount} GST ({item.gst_rate_snapshot}%)
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Multi-Warehouse Shipments & Tracking */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
              <Truck className="h-4 w-4 text-emerald-700" />
              Shipments &amp; Warehouse Tracking
            </h2>
            {order.shipments.length === 0 ? (
              <p className="mt-2 text-xs text-slate-500">
                Shipments appear once warehouse staff complete picking for your confirmed order.
              </p>
            ) : (
              <div className="mt-3 space-y-4">
                {order.shipments.map((shp) => (
                  <div key={shp.id} className="rounded-lg border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-mono text-sm font-semibold text-slate-900">
                          {shp.shipment_number}
                        </span>
                        <span className="ml-2 text-xs text-slate-500">
                          From {shp.warehouse_code} ({shp.warehouse_name})
                        </span>
                      </div>
                      <StatusBadge
                        variant={shp.status === "dispatched" ? "success" : "warning"}
                        label={shp.status}
                      />
                    </div>
                    {shp.awb_tracking_number && (
                      <p className="mt-1 text-xs text-slate-700">
                        Carrier: <span className="font-medium">{shp.carrier_name}</span> • AWB:{" "}
                        <span className="font-mono font-semibold">{shp.awb_tracking_number}</span>
                      </p>
                    )}

                    <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-xs">
                      {shp.tracking_events.map((ev) => (
                        <li key={ev.id} className="flex items-start justify-between gap-3">
                          <div>
                            <span className="font-semibold text-slate-800">{ev.status}</span>
                            {ev.location ? ` (${ev.location})` : ""} — {ev.description}
                          </div>
                          <span className="shrink-0 text-slate-400">
                            {new Date(ev.event_time).toLocaleString()}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Status Timeline */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Order Timeline</h2>
            <ul className="mt-3 space-y-2 text-xs">
              {order.status_history.map((h) => (
                <li
                  key={h.id}
                  className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2 last:border-0"
                >
                  <div>
                    <span className="font-semibold text-slate-900">{h.to_status}</span>
                    {h.notes ? <span className="text-slate-600"> — {h.notes}</span> : null}
                  </div>
                  <span className="text-slate-400">
                    {new Date(h.created_at).toLocaleString()}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>

        {/* Summary & Address */}
        <aside className="space-y-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Payment Summary</h2>
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between text-slate-600">
                <dt>Subtotal</dt>
                <dd>&#8377;{order.subtotal_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>GST</dt>
                <dd>&#8377;{order.tax_amount}</dd>
              </div>
              <div className="flex justify-between text-slate-600">
                <dt>Shipping</dt>
                <dd>&#8377;{order.shipping_amount}</dd>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2 font-bold text-slate-900">
                <dt>Total</dt>
                <dd>&#8377;{order.total_amount}</dd>
              </div>
            </dl>
            {canCancel && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleCancelOrder()}
                className="mt-4 w-full rounded-lg border border-rose-300 px-3 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-50"
              >
                Cancel Order
              </button>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 text-xs text-slate-600 shadow-xs">
            <h3 className="text-sm font-semibold text-slate-900">Delivery Address</h3>
            <p className="mt-1 font-medium text-slate-800">
              {order.shipping_address_snapshot.recipient_name}
            </p>
            <p>{order.shipping_address_snapshot.address_line1}</p>
            {order.shipping_address_snapshot.address_line2 && (
              <p>{order.shipping_address_snapshot.address_line2}</p>
            )}
            <p>
              {order.shipping_address_snapshot.city_or_village},{" "}
              {order.shipping_address_snapshot.district_name} —{" "}
              {order.shipping_address_snapshot.pincode}
            </p>
            <p className="mt-0.5">{order.shipping_address_snapshot.recipient_phone}</p>
          </div>
        </aside>
      </div>
    </div>
  );
}

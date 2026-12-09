import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, PackageCheck, RefreshCw } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchMyOrders } from "../../services/ordersApi";
import type { OrderSummaryItem } from "../../types/orders";

function orderStatusVariant(status: string): "success" | "warning" | "neutral" {
  if (status === "confirmed" || status === "shipped" || status === "delivered") return "success";
  if (status === "pending_payment" || status === "processing" || status === "partially_shipped") {
    return "warning";
  }
  return "neutral";
}

export function CustomerOrdersPage() {
  const [orders, setOrders] = useState<OrderSummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMyOrders(1);
      setOrders(data.items);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to load your orders.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <PackageCheck className="h-5 w-5 text-emerald-700" />
            My Orders &amp; Tracking
          </h1>
          <p className="mt-1 text-xs text-slate-600">
            Track payment confirmation, warehouse picking/packing, and courier dispatch updates.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadOrders()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white" />
      ) : orders.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
          <PackageCheck className="mx-auto h-8 w-8 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-700">You have no orders yet.</p>
          <Link
            to="/catalog"
            className="mt-3 inline-flex rounded-lg bg-emerald-700 px-4 py-2 text-xs font-semibold text-white"
          >
            Explore Catalog
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {orders.map((ord) => (
            <div
              key={ord.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-sm font-bold text-slate-900">
                    {ord.order_number}
                  </span>
                  <StatusBadge variant={orderStatusVariant(ord.status)} label={ord.status} />
                  <StatusBadge
                    variant={ord.payment_status === "paid" ? "success" : "neutral"}
                    label={`Payment: ${ord.payment_status}`}
                  />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {ord.item_count} line(s) • {ord.total_quantity} unit(s) • Placed{" "}
                  {new Date(ord.placed_at || ord.created_at).toLocaleString()}
                </p>
              </div>

              <div className="flex items-center gap-4">
                <div className="text-right">
                  <p className="text-base font-bold text-slate-900">&#8377;{ord.total_amount}</p>
                  <p className="text-[11px] text-slate-500">Incl. GST &amp; Shipping</p>
                </div>
                <Link
                  to={`/orders/${ord.id}`}
                  className="inline-flex items-center gap-1 rounded-lg border border-emerald-600 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
                >
                  View &amp; Track
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

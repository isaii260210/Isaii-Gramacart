import { useCallback, useEffect, useState } from "react";
import { Loader2, MapPin, Plus, Trash2 } from "lucide-react";
import { AddressFormCard } from "../../components/AddressFormCard";
import type { ApiErrorShape } from "../../services/apiClient";
import { deleteMyAddress, fetchMyAddresses } from "../../services/authApi";
import type { UserAddress } from "../../types/auth";

export function CustomerAddressesPage() {
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setAddresses(await fetchMyAddresses());
    } catch (err) {
      setError((err as ApiErrorShape).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleDelete = async (addressId: string) => {
    setError(null);
    try {
      await deleteMyAddress(addressId);
      await load();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to remove address.");
    }
  };

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <MapPin className="h-5 w-5 text-emerald-700" />
            <h1 className="text-lg font-semibold text-slate-900">My Delivery Addresses</h1>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Manage Tamil Nadu delivery addresses verified against serviceable GramaKart hubs.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowAdd((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
        >
          <Plus className="h-3.5 w-3.5" />
          New Address
        </button>
      </div>

      {showAdd && (
        <AddressFormCard
          onCancel={() => setShowAdd(false)}
          onCreated={() => {
            setShowAdd(false);
            void load();
          }}
        />
      )}

      {loading && (
        <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading addresses...
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          {error}
        </div>
      )}
      {!loading && !error && addresses.length === 0 && !showAdd && (
        <p className="text-sm text-slate-500">
          No saved delivery addresses yet. Add a delivery address above to proceed to checkout.
        </p>
      )}
      {!loading && addresses.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2">
          {addresses.map((addr) => (
            <div key={addr.id} className="rounded-lg border border-slate-200 p-4 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-900">{addr.label}</span>
                <div className="flex items-center gap-2">
                  {addr.is_default && (
                    <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700">
                      Default
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleDelete(addr.id)}
                    aria-label="Delete address"
                    className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
              <p className="mt-1 font-medium text-slate-800">{addr.recipient_name}</p>
              <p className="text-xs text-slate-600">
                {addr.address_line1}
                {addr.address_line2 ? `, ${addr.address_line2}` : ""}
              </p>
              <p className="text-xs text-slate-500">
                {addr.city_or_village} • {addr.recipient_phone}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

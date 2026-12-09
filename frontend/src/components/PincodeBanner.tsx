import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, MapPin, Truck, X } from "lucide-react";
import { usePincode } from "../app/PincodeContext";

export function PincodeBanner() {
  const { pincode, lookup, checking, error, applyPincode, clearPincode } = usePincode();
  const [inputCode, setInputCode] = useState(pincode);

  useEffect(() => {
    setInputCode(pincode);
  }, [pincode]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    await applyPincode(inputCode);
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="flex items-start gap-2.5">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
          <div>
            <p className="text-sm font-semibold text-slate-900">Delivery PIN Code &amp; Serviceability</p>
            <p className="text-xs text-slate-500">
              Check hub routing, estimated delivery SLA, and serviceable warehouse stock.
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={inputCode}
            onChange={(e) => setInputCode(e.target.value)}
            maxLength={6}
            placeholder="Enter 6-digit PIN (e.g. 625001)"
            className="w-48 rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-emerald-600 focus:outline-none"
          />
          <button
            type="submit"
            disabled={checking}
            className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
          >
            {checking ? "Checking..." : "Check PIN"}
          </button>
          {pincode && (
            <button
              type="button"
              onClick={() => {
                clearPincode();
                setInputCode("");
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
            >
              <X className="h-3.5 w-3.5" />
              Clear
            </button>
          )}
        </form>
      </div>

      {error && (
        <p className="mt-2.5 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">{error}</p>
      )}

      {lookup && !error && (
        <div className="mt-2.5 flex flex-wrap items-center gap-3 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
          <span className="inline-flex items-center gap-1 font-medium">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" />
            {lookup.code} — {lookup.locality_name}, {lookup.district.name} ({lookup.state.code})
          </span>
          {lookup.is_serviceable && lookup.primary_warehouse ? (
            <span className="inline-flex items-center gap-1 text-emerald-800">
              <Truck className="h-3.5 w-3.5" />
              Hub {lookup.primary_warehouse.warehouse_code} ({lookup.primary_warehouse.warehouse_city}) • Est.{" "}
              {lookup.primary_warehouse.estimated_delivery_days} day(s) • Base shipping &#8377;
              {lookup.primary_warehouse.base_shipping_fee}
            </span>
          ) : (
            <span className="font-medium text-amber-800">
              Not currently covered by an active GramaKart hub.
            </span>
          )}
        </div>
      )}
    </div>
  );
}

import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { MapPin, RefreshCw, Search, Server, ShoppingBag, ShoppingCart } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchDistricts, fetchStates, lookupPincode } from "../../services/geographyApi";
import { fetchBackendHealth } from "../../services/healthApi";
import type { DistrictItem, PincodeLookup, StateItem } from "../../types/geography";
import type { HealthResponse } from "../../types/health";

export function CustomerHomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [loadingHealth, setLoadingHealth] = useState(true);

  const [states, setStates] = useState<StateItem[]>([]);
  const [selectedStateId, setSelectedStateId] = useState<string>("");
  const [districts, setDistricts] = useState<DistrictItem[]>([]);
  const [geoError, setGeoError] = useState<string | null>(null);

  const [pincodeInput, setPincodeInput] = useState("625001");
  const [pincodeResult, setPincodeResult] = useState<PincodeLookup | null>(null);
  const [pincodeError, setPincodeError] = useState<string | null>(null);
  const [checkingPincode, setCheckingPincode] = useState(false);

  const loadHealth = async () => {
    setLoadingHealth(true);
    setHealthError(null);
    try {
      const data = await fetchBackendHealth();
      setHealth(data);
    } catch (err) {
      setHealthError((err as ApiErrorShape).message);
      setHealth(null);
    } finally {
      setLoadingHealth(false);
    }
  };

  const loadGeography = async () => {
    setGeoError(null);
    try {
      const stateRes = await fetchStates(false);
      setStates(stateRes.items);
      const launchState = stateRes.items.find((s) => s.is_launch_active) ?? stateRes.items[0];
      if (launchState) {
        setSelectedStateId(launchState.id);
        const distRes = await fetchDistricts(launchState.id);
        setDistricts(distRes.items);
      }
    } catch (err) {
      setGeoError((err as ApiErrorShape).message);
    }
  };

  useEffect(() => {
    void loadHealth();
    void loadGeography();
  }, []);

  const handleStateChange = async (stateId: string) => {
    setSelectedStateId(stateId);
    setGeoError(null);
    try {
      const distRes = await fetchDistricts(stateId);
      setDistricts(distRes.items);
    } catch (err) {
      setGeoError((err as ApiErrorShape).message);
    }
  };

  const handlePincodeLookup = async (e: FormEvent) => {
    e.preventDefault();
    setCheckingPincode(true);
    setPincodeError(null);
    setPincodeResult(null);
    try {
      const data = await lookupPincode(pincodeInput.trim());
      setPincodeResult(data);
    } catch (err) {
      setPincodeError((err as ApiErrorShape).message);
    } finally {
      setCheckingPincode(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Server className="h-4 w-4 text-emerald-700" />
              Phase 2B System Readiness
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Live FastAPI backend connectivity, database readiness, and Tamil Nadu geography APIs.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadHealth()}
            disabled={loadingHealth}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loadingHealth ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          {loadingHealth && <StatusBadge variant="neutral" label="Checking backend..." />}
          {!loadingHealth && health && (
            <>
              <StatusBadge variant="success" label={`${health.service} (${health.version})`} />
              <StatusBadge
                variant={health.database.status === "connected" ? "success" : "warning"}
                label={`Database: ${health.database.status}`}
              />
            </>
          )}
          {!loadingHealth && healthError && (
            <StatusBadge variant="warning" label={`API offline: ${healthError}`} />
          )}

          <div className="ml-auto flex flex-wrap gap-2">
            <Link
              to="/catalog"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
            >
              <ShoppingBag className="h-3.5 w-3.5" />
              Browse Shared Catalog
            </Link>
            <Link
              to="/cart"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <ShoppingCart className="h-3.5 w-3.5" />
              View Cart
            </Link>
          </div>
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <MapPin className="h-4 w-4 text-emerald-700" />
            Tamil Nadu Launch &amp; Pan-India Geography
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Backed by GET /api/v1/geography/states and /districts.
          </p>

          {geoError && (
            <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">{geoError}</p>
          )}

          <div className="mt-4 space-y-3">
            <div>
              <label className="block text-xs font-medium text-slate-700">State</label>
              <select
                value={selectedStateId}
                onChange={(e) => void handleStateChange(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {states.length === 0 && <option value="">No states loaded yet</option>}
                {states.map((st) => (
                  <option key={st.id} value={st.id}>
                    {st.name} (GST {st.gst_state_code}) {st.is_launch_active ? "• Launch Active" : "• Expansion"}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <p className="text-xs font-medium text-slate-700">
                Active Districts ({districts.length})
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {districts.length === 0 ? (
                  <span className="text-xs text-slate-500">
                    Seed data will populate Tamil Nadu districts once migrations &amp; seed run.
                  </span>
                ) : (
                  districts.map((dist) => (
                    <span
                      key={dist.id}
                      className="rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700"
                    >
                      {dist.name}
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Search className="h-4 w-4 text-emerald-700" />
            PIN Code Serviceability Lookup
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Checks GET /api/v1/geography/pincodes/&#123;code&#125; for hub routing &amp; ETA.
          </p>

          <form onSubmit={(e) => void handlePincodeLookup(e)} className="mt-4 flex gap-2">
            <input
              type="text"
              value={pincodeInput}
              onChange={(e) => setPincodeInput(e.target.value)}
              maxLength={6}
              placeholder="e.g. 625001"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={checkingPincode}
              className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              {checkingPincode ? "Checking..." : "Check"}
            </button>
          </form>

          {pincodeError && (
            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
              {pincodeError}
            </div>
          )}

          {pincodeResult && (
            <div className="mt-4 space-y-2 rounded-lg border border-emerald-200 bg-emerald-50/50 p-4 text-sm">
              <p className="font-semibold text-slate-900">
                {pincodeResult.code} — {pincodeResult.locality_name}
              </p>
              <p className="text-xs text-slate-600">
                {pincodeResult.district.name}, {pincodeResult.state.name}
              </p>
              {pincodeResult.primary_warehouse ? (
                <p className="text-xs text-emerald-800">
                  Fulfilled by <strong>{pincodeResult.primary_warehouse.warehouse_code}</strong> (
                  {pincodeResult.primary_warehouse.warehouse_name}) • ETA{" "}
                  {pincodeResult.primary_warehouse.estimated_delivery_days} day(s) • Base shipping ₹
                  {pincodeResult.primary_warehouse.base_shipping_fee}
                </p>
              ) : (
                <p className="text-xs text-amber-700">Not currently serviceable by a hub.</p>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}

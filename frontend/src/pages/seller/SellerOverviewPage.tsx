import { useEffect, useState } from "react";
import { Loader2, Store } from "lucide-react";
import type { ApiErrorShape } from "../../services/apiClient";
import { fetchSellerOnboardingStatus } from "../../services/portalApi";
import type { SellerOnboardingStatus } from "../../types/portals";

export function SellerOverviewPage() {
  const [statusData, setStatusData] = useState<SellerOnboardingStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        setStatusData(await fetchSellerOnboardingStatus());
      } catch (err) {
        setError((err as ApiErrorShape).message);
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, []);

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex items-center gap-2.5">
          <Store className="h-5 w-5 text-teal-700" />
          <h1 className="text-lg font-semibold text-slate-900">Seller &amp; Manufacturing Portal</h1>
        </div>
        <p className="mt-1 text-sm text-slate-600">
          Verifies seller-scoped access via GET /api/v1/seller/onboarding/status.
        </p>

        {loading && (
          <div className="mt-4 flex items-center gap-2 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" />
            Checking seller onboarding status...
          </div>
        )}
        {!loading && error && (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            {error}
          </div>
        )}
        {!loading && statusData && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm">
            <p className="font-semibold text-slate-900">{statusData.business_name}</p>
            <p className="text-xs text-slate-600">
              Status: <span className="font-medium uppercase">{statusData.onboarding_status}</span> •
              Documents uploaded: {statusData.documents.length}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

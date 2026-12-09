import { useCallback, useEffect, useState } from "react";
import { Check, ExternalLink, ShieldAlert, UserCheck, X } from "lucide-react";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import {
  decideAdminSeller,
  fetchAdminSellerDetail,
  fetchAdminSellers,
  fetchDocumentDownloadUrl,
  reviewAdminSellerDocument,
} from "../../services/sellerOnboardingApi";
import type { AdminSellerDetail, AdminSellerListItem } from "../../types/sellerOnboarding";

const STATUS_FILTERS = ["submitted", "under_review", "approved", "rejected", "suspended", ""];

export function AdminSellersPage() {
  const [statusFilter, setStatusFilter] = useState("submitted");
  const [sellers, setSellers] = useState<AdminSellerListItem[]>([]);
  const [selectedSellerId, setSelectedSellerId] = useState<string>("");
  const [detail, setDetail] = useState<AdminSellerDetail | null>(null);
  const [decisionReason, setDecisionReason] = useState("");
  const [docNotes, setDocNotes] = useState<Record<string, string>>({});

  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const rows = await fetchAdminSellers(statusFilter || undefined);
      setSellers(rows);
      if (rows.length > 0 && !rows.some((r) => r.id === selectedSellerId)) {
        setSelectedSellerId(rows[0].id);
      } else if (rows.length === 0) {
        setSelectedSellerId("");
        setDetail(null);
      }
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load seller applications.");
    } finally {
      setLoadingList(false);
    }
  }, [statusFilter, selectedSellerId]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  const loadDetail = useCallback(async () => {
    if (!selectedSellerId) {
      setDetail(null);
      return;
    }
    setLoadingDetail(true);
    try {
      setDetail(await fetchAdminSellerDetail(selectedSellerId));
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to load seller details.");
    } finally {
      setLoadingDetail(false);
    }
  }, [selectedSellerId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const handleReviewDoc = async (docId: string, status: "verified" | "rejected") => {
    if (!detail) return;
    setError(null);
    setNotice(null);
    try {
      await reviewAdminSellerDocument(detail.id, docId, status, docNotes[docId]);
      setNotice(`Document marked ${status}.`);
      await loadDetail();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Document review update failed.");
    }
  };

  const handleDecision = async (
    decision: "under_review" | "approved" | "rejected" | "suspended"
  ) => {
    if (!detail) return;
    setError(null);
    setNotice(null);
    try {
      const updated = await decideAdminSeller(detail.id, decision, decisionReason);
      setDetail(updated);
      setDecisionReason("");
      setNotice(`Seller application updated to '${updated.onboarding_status}'.`);
      await loadList();
    } catch (err) {
      setError((err as ApiErrorShape).message || "Seller decision failed.");
    }
  };

  const handleOpenSignedDoc = async (docId: string) => {
    setError(null);
    try {
      const url = await fetchDocumentDownloadUrl(docId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to fetch signed download URL.");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <UserCheck className="h-5 w-5 text-slate-800" />
            Admin Seller KYC &amp; Approval Queue
          </h1>
          <p className="text-xs text-slate-500">
            Verify private KYC documents and approve or reject seller onboarding applications.
          </p>
        </div>

        <div className="flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1">
          {STATUS_FILTERS.map((st) => (
            <button
              key={st || "all"}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize ${
                statusFilter === st ? "bg-slate-800 text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {st ? st.replace("_", " ") : "All"}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
          {notice}
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        {/* Seller list */}
        <div className="space-y-2">
          {loadingList ? (
            <div className="h-40 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ) : sellers.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-500">
              No seller applications found for this filter.
            </div>
          ) : (
            sellers.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setSelectedSellerId(item.id)}
                className={`w-full rounded-xl border p-4 text-left transition-colors ${
                  selectedSellerId === item.id
                    ? "border-slate-800 bg-slate-50 shadow-xs"
                    : "border-slate-200 bg-white hover:bg-slate-50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-900">{item.business_name}</span>
                  <StatusBadge
                    variant={
                      item.onboarding_status === "approved"
                        ? "success"
                        : item.onboarding_status === "rejected" || item.onboarding_status === "suspended"
                        ? "warning"
                        : "neutral"
                    }
                    label={item.onboarding_status}
                  />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {item.applicant_name} ({item.applicant_email})
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {item.seller_type} • {item.document_count} doc(s)
                </p>
              </button>
            ))
          )}
        </div>

        {/* Selected seller details */}
        <div className="lg:col-span-2">
          {loadingDetail ? (
            <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ) : !detail ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              Select a seller application on the left to review KYC details.
            </div>
          ) : (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-slate-100 pb-4">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">{detail.business_name}</h2>
                  <p className="text-xs text-slate-500">
                    Legal: {detail.legal_name} • Applicant: {detail.applicant_name} ({detail.applicant_email})
                  </p>
                </div>
                <StatusBadge
                  variant={detail.onboarding_status === "approved" ? "success" : "neutral"}
                  label={detail.onboarding_status}
                />
              </div>

              <div className="grid gap-3 text-xs sm:grid-cols-2">
                <div>
                  <span className="text-slate-400">PAN:</span>{" "}
                  <span className="font-medium text-slate-900">{detail.pan_number}</span>
                </div>
                <div>
                  <span className="text-slate-400">GSTIN:</span>{" "}
                  <span className="font-medium text-slate-900">{detail.gstin || "Unregistered"}</span>
                </div>
                <div>
                  <span className="text-slate-400">Bank Account:</span>{" "}
                  <span className="font-medium text-slate-900">
                    {detail.bank_account_holder} (****{detail.bank_account_number_last4}, IFSC{" "}
                    {detail.bank_ifsc_code})
                  </span>
                </div>
                <div>
                  <span className="text-slate-400">Origin Address:</span>{" "}
                  <span className="font-medium text-slate-900">{detail.origin_address}</span>
                </div>
              </div>

              <div className="border-t border-slate-100 pt-4">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Submitted KYC Documents ({detail.documents.length})
                </h3>
                {detail.documents.length === 0 ? (
                  <p className="mt-2 text-xs text-slate-500">No documents submitted.</p>
                ) : (
                  <div className="mt-2 space-y-2.5">
                    {detail.documents.map((doc) => (
                      <div key={doc.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <span className="font-semibold text-slate-900">{doc.document_type}</span>{" "}
                            <span className="text-slate-500">({doc.original_filename})</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge
                              variant={
                                doc.verification_status === "verified"
                                  ? "success"
                                  : doc.verification_status === "rejected"
                                  ? "warning"
                                  : "neutral"
                              }
                              label={doc.verification_status}
                            />
                            <button
                              type="button"
                              onClick={() => void handleOpenSignedDoc(doc.id)}
                              className="inline-flex items-center gap-1 rounded border border-slate-300 px-2 py-1 text-[11px] font-medium hover:bg-slate-50"
                            >
                              <ExternalLink className="h-3 w-3" />
                              View
                            </button>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-2">
                          <input
                            type="text"
                            placeholder="Reviewer note (required if rejecting)"
                            value={docNotes[doc.id] ?? doc.reviewer_notes ?? ""}
                            onChange={(e) =>
                              setDocNotes((prev) => ({ ...prev, [doc.id]: e.target.value }))
                            }
                            className="flex-1 rounded border border-slate-300 px-2.5 py-1 text-xs"
                          />
                          <button
                            type="button"
                            onClick={() => void handleReviewDoc(doc.id, "verified")}
                            className="inline-flex items-center gap-1 rounded bg-emerald-700 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-emerald-800"
                          >
                            <Check className="h-3 w-3" />
                            Verify
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleReviewDoc(doc.id, "rejected")}
                            className="inline-flex items-center gap-1 rounded border border-rose-300 px-2.5 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50"
                          >
                            <X className="h-3 w-3" />
                            Reject Doc
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="border-t border-slate-100 pt-4 space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Admin Decision
                </h3>
                <input
                  type="text"
                  placeholder="Decision notes / rejection reason (required for reject or suspend)"
                  value={decisionReason}
                  onChange={(e) => setDecisionReason(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => void handleDecision("under_review")}
                    className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Mark Under Review
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDecision("approved")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-800"
                  >
                    <Check className="h-3.5 w-3.5" />
                    Approve &amp; Activate Seller Role
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDecision("rejected")}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-300 px-3.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                  >
                    <X className="h-3.5 w-3.5" />
                    Reject
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleDecision("suspended")}
                    className="inline-flex items-center gap-1 rounded-lg border border-amber-300 px-3 py-1.5 text-xs font-medium text-amber-800 hover:bg-amber-50"
                  >
                    <ShieldAlert className="h-3.5 w-3.5" />
                    Suspend
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

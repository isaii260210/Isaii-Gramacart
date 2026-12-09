import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  ExternalLink,
  FileCheck2,
  MapPin,
  RefreshCw,
  Send,
  Upload,
} from "lucide-react";
import { useAuth } from "../../app/AuthContext";
import { StatusBadge } from "../../components/StatusBadge";
import type { ApiErrorShape } from "../../services/apiClient";
import { lookupPincode } from "../../services/geographyApi";
import {
  fetchDocumentDownloadUrl,
  fetchMyOnboardingDetail,
  registerSellerDocument,
  requestDocumentUploadUrl,
  saveSellerOnboarding,
  submitSellerOnboarding,
} from "../../services/sellerOnboardingApi";
import type {
  DocumentType,
  SellerOnboardingDetail,
  SellerType,
} from "../../types/sellerOnboarding";

const DOC_TYPE_LABELS: Array<{ value: DocumentType; label: string }> = [
  { value: "pan_card", label: "PAN Card (Required)" },
  { value: "bank_cancelled_cheque", label: "Bank Cancelled Cheque (Required)" },
  { value: "gst_certificate", label: "GST Certificate (Required if GSTIN set)" },
  { value: "udyam_certificate", label: "Udyam / MSME Certificate" },
  { value: "fssai_license", label: "FSSAI License" },
  { value: "fpo_registration", label: "FPO / SHG Registration" },
  { value: "aadhaar_masked", label: "Masked Aadhaar" },
  { value: "other", label: "Other Supporting Document" },
];

export function SellerOnboardingPage() {
  const { refreshProfile, hasRole } = useAuth();
  const [seller, setSeller] = useState<SellerOnboardingDetail | null>(null);
  const [loading, setLoading] = useState(true);

  const [businessName, setBusinessName] = useState("");
  const [legalName, setLegalName] = useState("");
  const [sellerType, setSellerType] = useState<SellerType>("fpo_cooperative");
  const [panNumber, setPanNumber] = useState("");
  const [gstin, setGstin] = useState("");
  const [udyam, setUdyam] = useState("");
  const [fssai, setFssai] = useState("");
  const [bankHolder, setBankHolder] = useState("");
  const [bankAccount, setBankAccount] = useState("");
  const [bankIfsc, setBankIfsc] = useState("");
  const [originAddress, setOriginAddress] = useState("");
  const [originPinInput, setOriginPinInput] = useState("638001");
  const [originPincodeId, setOriginPincodeId] = useState("");
  const [originPinLabel, setOriginPinLabel] = useState("");

  const [docType, setDocType] = useState<DocumentType>("pan_card");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const populateForm = (data: SellerOnboardingDetail) => {
    setSeller(data);
    setBusinessName(data.business_name);
    setLegalName(data.legal_name);
    setSellerType(data.seller_type);
    setPanNumber(data.pan_number);
    setGstin(data.gstin ?? "");
    setUdyam(data.udyam_registration_no ?? "");
    setFssai(data.fssai_license_no ?? "");
    setBankHolder(data.bank_account_holder);
    setBankAccount("");
    setBankIfsc(data.bank_ifsc_code);
    setOriginAddress(data.origin_address);
    setOriginPincodeId(data.origin_pincode_id);
  };

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMyOnboardingDetail();
      populateForm(data);
    } catch (err) {
      const apiErr = err as ApiErrorShape;
      if (apiErr.status === 404) {
        setSeller(null);
      } else {
        setError(apiErr.message || "Unable to fetch onboarding status.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const handleResolvePincode = async () => {
    setError(null);
    try {
      const res = await lookupPincode(originPinInput.trim());
      setOriginPincodeId(res.id);
      setOriginPinLabel(`${res.code} — ${res.locality_name}, ${res.district.name}`);
    } catch (err) {
      setOriginPinLabel("");
      setError((err as ApiErrorShape).message || "Invalid origin PIN code.");
    }
  };

  const isLocked =
    seller !== null && ["approved", "suspended", "under_review"].includes(seller.onboarding_status);

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    if (!originPincodeId) {
      setError("Verify a valid 6-digit origin PIN code first.");
      return;
    }
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const saved = await saveSellerOnboarding({
        business_name: businessName,
        legal_name: legalName,
        seller_type: sellerType,
        pan_number: panNumber,
        gstin: gstin || null,
        udyam_registration_no: udyam || null,
        fssai_license_no: fssai || null,
        bank_account_holder: bankHolder,
        bank_account_number: bankAccount || null,
        bank_ifsc_code: bankIfsc,
        origin_address: originAddress,
        origin_pincode_id: originPincodeId,
      });
      populateForm(saved);
      setNotice("Seller onboarding profile saved.");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to save onboarding details.");
    } finally {
      setSaving(false);
    }
  };

  const handleUploadDocument = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Select a PDF, JPEG, PNG, or WebP document first.");
      return;
    }
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const signed = await requestDocumentUploadUrl({
        document_type: docType,
        filename: selectedFile.name,
        mime_type: selectedFile.type || "application/pdf",
        file_size_bytes: selectedFile.size,
      });
      const putRes = await fetch(signed.upload_url, {
        method: "PUT",
        headers: { "Content-Type": selectedFile.type || "application/octet-stream" },
        body: selectedFile,
      });
      if (!putRes.ok) {
        throw new Error(`Storage upload returned HTTP ${putRes.status}`);
      }
      await registerSellerDocument({
        document_type: docType,
        storage_path: signed.storage_path,
        original_filename: selectedFile.name,
        mime_type: selectedFile.type || "application/pdf",
        file_size_bytes: selectedFile.size,
      });
      setSelectedFile(null);
      setNotice("KYC document uploaded privately and registered.");
      await loadStatus();
    } catch (err) {
      setError(
        (err as ApiErrorShape)?.message ||
          (err instanceof Error ? err.message : "Document upload failed.")
      );
    } finally {
      setUploading(false);
    }
  };

  const handleSubmitApplication = async () => {
    setSubmitting(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await submitSellerOnboarding();
      populateForm(updated);
      setNotice("Application submitted for Admin verification.");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to submit onboarding application.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleViewDocument = async (documentId: string) => {
    setError(null);
    try {
      const url = await fetchDocumentDownloadUrl(documentId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError((err as ApiErrorShape).message || "Unable to open private document.");
    }
  };

  if (loading) {
    return <div className="h-60 animate-pulse rounded-xl border border-slate-200 bg-white" />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold text-slate-900">
            <FileCheck2 className="h-5 w-5 text-emerald-700" />
            Seller Onboarding &amp; KYC Verification
          </h1>
          <p className="mt-0.5 text-xs text-slate-500">
            Submit business, bank, and private KYC documents. Seller role is activated only upon Admin approval.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {seller && (
            <StatusBadge
              variant={
                seller.onboarding_status === "approved"
                  ? "success"
                  : seller.onboarding_status === "rejected" || seller.onboarding_status === "suspended"
                  ? "warning"
                  : "neutral"
              }
              label={`Status: ${seller.onboarding_status}`}
            />
          )}
          <button
            type="button"
            onClick={() => void refreshProfile()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh Role
          </button>
          {hasRole("seller") && seller?.onboarding_status === "approved" && (
            <Link
              to="/seller/listings"
              className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800"
            >
              Manage Catalog &amp; Offers
            </Link>
          )}
        </div>
      </div>

      {seller?.onboarding_status === "rejected" && seller.rejection_reason && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <p className="font-semibold">Application Rejected</p>
          <p className="mt-1 text-xs">{seller.rejection_reason}</p>
          <p className="mt-1 text-xs text-rose-700">
            Update the fields or KYC documents below, save your profile, and re-submit.
          </p>
        </div>
      )}

      {seller?.onboarding_status === "approved" && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900">
          <CheckCircle2 className="h-5 w-5 text-emerald-700" />
          <span>
            Your seller account is <strong>approved</strong>. Refresh your role above if the Seller ERP portal link is not yet visible.
          </span>
        </div>
      )}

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

      {/* Business & Bank Details Form */}
      <form
        onSubmit={(e) => void handleSaveProfile(e)}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4"
      >
        <h2 className="text-sm font-semibold text-slate-900">1. Business &amp; Settlement Details</h2>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700">Business Name *</label>
            <input
              type="text"
              required
              disabled={isLocked}
              value={businessName}
              onChange={(e) => setBusinessName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Legal Entity Name *</label>
            <input
              type="text"
              required
              disabled={isLocked}
              value={legalName}
              onChange={(e) => setLegalName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Producer / Seller Type *</label>
            <select
              disabled={isLocked}
              value={sellerType}
              onChange={(e) => setSellerType(e.target.value as SellerType)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
            >
              <option value="fpo_cooperative">FPO / Cooperative</option>
              <option value="shg_collective">SHG Collective</option>
              <option value="individual_artisan">Individual Artisan / Farmer</option>
              <option value="msme_manufacturer">MSME Manufacturer</option>
              <option value="wholesaler">Wholesaler</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">PAN Number *</label>
            <input
              type="text"
              required
              disabled={isLocked}
              placeholder="ABCDE1234F"
              value={panNumber}
              onChange={(e) => setPanNumber(e.target.value.toUpperCase())}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">GSTIN (optional)</label>
            <input
              type="text"
              disabled={isLocked}
              placeholder="33ABCDE1234F1Z5"
              value={gstin}
              onChange={(e) => setGstin(e.target.value.toUpperCase())}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase disabled:bg-slate-50"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">Udyam No.</label>
              <input
                type="text"
                disabled={isLocked}
                value={udyam}
                onChange={(e) => setUdyam(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">FSSAI No.</label>
              <input
                type="text"
                disabled={isLocked}
                value={fssai}
                onChange={(e) => setFssai(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Bank Account Holder *</label>
            <input
              type="text"
              required
              disabled={isLocked}
              value={bankHolder}
              onChange={(e) => setBankHolder(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-700">
                Bank Account {seller ? `(Saved: ****${seller.bank_account_number_last4})` : "*"}
              </label>
              <input
                type="password"
                required={!seller}
                disabled={isLocked}
                placeholder={seller ? "Leave blank to keep" : "9-18 digits"}
                value={bankAccount}
                onChange={(e) => setBankAccount(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">IFSC Code *</label>
              <input
                type="text"
                required
                disabled={isLocked}
                placeholder="SBIN0001234"
                value={bankIfsc}
                onChange={(e) => setBankIfsc(e.target.value.toUpperCase())}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase disabled:bg-slate-50"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Origin PIN Code *</label>
            <div className="mt-1 flex gap-2">
              <input
                type="text"
                maxLength={6}
                disabled={isLocked}
                value={originPinInput}
                onChange={(e) => setOriginPinInput(e.target.value)}
                className="w-36 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="button"
                disabled={isLocked}
                onClick={() => void handleResolvePincode()}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <MapPin className="h-3.5 w-3.5" />
                Verify PIN
              </button>
            </div>
            {originPinLabel && (
              <p className="mt-1 text-xs text-emerald-700">{originPinLabel}</p>
            )}
            {!originPinLabel && originPincodeId && (
              <p className="mt-1 text-xs text-slate-500">Origin PIN linked.</p>
            )}
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Origin Address *</label>
            <input
              type="text"
              required
              disabled={isLocked}
              value={originAddress}
              onChange={(e) => setOriginAddress(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-50"
            />
          </div>
        </div>

        {!isLocked && (
          <button
            type="submit"
            disabled={saving}
            className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-60"
          >
            {saving ? "Saving..." : seller ? "Update Onboarding Draft" : "Save Onboarding Draft"}
          </button>
        )}
      </form>

      {/* Private KYC Documents */}
      {seller && (
        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">2. Private KYC Documents</h2>
              <p className="text-xs text-slate-500">
                Required before submission: PAN Card, Bank Cancelled Cheque
                {seller.gstin ? ", and GST Certificate" : ""}.
              </p>
            </div>

            {!isLocked && ["draft", "rejected"].includes(seller.onboarding_status) && (
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleSubmitApplication()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-60"
              >
                <Send className="h-3.5 w-3.5" />
                {submitting ? "Submitting..." : "Submit for Admin Review"}
              </button>
            )}
          </div>

          {!isLocked && (
            <form onSubmit={(e) => void handleUploadDocument(e)} className="flex flex-wrap items-end gap-3 rounded-lg bg-slate-50 p-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Document Type</label>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value as DocumentType)}
                  className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs"
                >
                  {DOC_TYPE_LABELS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex-1 min-w-[200px]">
                <label className="block text-xs font-medium text-slate-700">File (PDF/JPG/PNG/WebP, max 10MB)</label>
                <input
                  type="file"
                  accept="application/pdf,image/jpeg,image/png,image/webp"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                  className="mt-1 block w-full text-xs text-slate-600"
                />
              </div>
              <button
                type="submit"
                disabled={uploading || !selectedFile}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-900 disabled:opacity-50"
              >
                <Upload className="h-3.5 w-3.5" />
                {uploading ? "Uploading..." : "Upload Document"}
              </button>
            </form>
          )}

          {seller.documents.length === 0 ? (
            <p className="text-xs text-slate-500">No KYC documents uploaded yet.</p>
          ) : (
            <div className="space-y-2">
              {seller.documents.map((doc) => (
                <div
                  key={doc.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">{doc.document_type}</span>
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
                    </div>
                    <p className="text-slate-500">
                      {doc.original_filename} ({Math.ceil(doc.file_size_bytes / 1024)} KB)
                    </p>
                    {doc.reviewer_notes && (
                      <p className="text-rose-700">Note: {doc.reviewer_notes}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleViewDocument(doc.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Signed View
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}

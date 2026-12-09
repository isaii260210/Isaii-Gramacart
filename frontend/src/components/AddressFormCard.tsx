import { useState, type FormEvent } from "react";
import { CheckCircle2, MapPin, Plus, ShieldAlert } from "lucide-react";
import { usePincode } from "../app/PincodeContext";
import type { ApiErrorShape } from "../services/apiClient";
import { createMyAddress } from "../services/authApi";
import { lookupPincode } from "../services/geographyApi";
import type { UserAddress } from "../types/auth";
import type { PincodeLookup } from "../types/geography";

interface AddressFormCardProps {
  onCreated: (address: UserAddress, pincodeCode: string) => void;
  onCancel?: () => void;
}

export function AddressFormCard({ onCreated, onCancel }: AddressFormCardProps) {
  const { pincode, applyPincode } = usePincode();
  const [label, setLabel] = useState("Home");
  const [recipientName, setRecipientName] = useState("");
  const [recipientPhone, setRecipientPhone] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [addressLine2, setAddressLine2] = useState("");
  const [landmark, setLandmark] = useState("");
  const [pinInput, setPinInput] = useState(pincode || "625001");
  const [pinLookup, setPinLookup] = useState<PincodeLookup | null>(null);
  const [cityOrVillage, setCityOrVillage] = useState("");
  const [isDefault, setIsDefault] = useState(true);

  const [checkingPin, setCheckingPin] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const verifyPin = async () => {
    setCheckingPin(true);
    setError(null);
    try {
      const info = await lookupPincode(pinInput.trim());
      setPinLookup(info);
      setCityOrVillage((prev) => prev || info.district.name);
      if (info.is_serviceable) {
        await applyPincode(info.code);
      }
      return info;
    } catch (err) {
      setPinLookup(null);
      setError((err as ApiErrorShape).message || "Invalid or unsupported PIN code.");
      return null;
    } finally {
      setCheckingPin(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    let resolvedPin = pinLookup;
    if (!resolvedPin || resolvedPin.code !== pinInput.trim()) {
      resolvedPin = await verifyPin();
      if (!resolvedPin) return;
    }
    setSubmitting(true);
    try {
      const created = await createMyAddress({
        label: label.trim() || "Home",
        recipient_name: recipientName.trim(),
        recipient_phone: recipientPhone.trim(),
        address_line1: addressLine1.trim(),
        address_line2: addressLine2.trim() || null,
        landmark: landmark.trim() || null,
        city_or_village: cityOrVillage.trim() || resolvedPin.district.name,
        pincode_id: resolvedPin.id,
        is_default: isDefault,
      });
      onCreated(created, resolvedPin.code);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Failed to save delivery address.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4"
    >
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
          <Plus className="h-4 w-4 text-emerald-700" />
          Add Delivery Address
        </span>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="text-xs text-slate-600 hover:underline"
          >
            Cancel
          </button>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Label</label>
          <input
            type="text"
            required
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder="Home / Farm"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Recipient Name</label>
          <input
            type="text"
            required
            minLength={2}
            value={recipientName}
            onChange={(e) => setRecipientName(e.target.value)}
            placeholder="Full name"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">Phone Number</label>
          <input
            type="tel"
            required
            pattern="^\+?[0-9]{10,15}$"
            value={recipientPhone}
            onChange={(e) => setRecipientPhone(e.target.value)}
            placeholder="+919876543210"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="sm:col-span-2">
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Address Line 1
          </label>
          <input
            type="text"
            required
            minLength={4}
            value={addressLine1}
            onChange={(e) => setAddressLine1(e.target.value)}
            placeholder="Door No., Street / Village Road"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Delivery PIN Code
          </label>
          <div className="flex gap-1.5">
            <input
              type="text"
              required
              maxLength={6}
              value={pinInput}
              onChange={(e) => setPinInput(e.target.value)}
              placeholder="625001"
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
            />
            <button
              type="button"
              disabled={checkingPin}
              onClick={() => void verifyPin()}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Verify
            </button>
          </div>
          {pinLookup && (
            <p className="mt-1 flex items-center gap-1 text-[11px] text-emerald-700">
              <CheckCircle2 className="h-3 w-3" />
              {pinLookup.district.name}, {pinLookup.state.name} (
              {pinLookup.is_serviceable ? "Serviceable" : "Not Serviceable"})
            </p>
          )}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">City / Village</label>
          <input
            type="text"
            required
            minLength={2}
            value={cityOrVillage}
            onChange={(e) => setCityOrVillage(e.target.value)}
            placeholder="e.g. Madurai"
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Address Line 2 (optional)
          </label>
          <input
            type="text"
            value={addressLine2}
            onChange={(e) => setAddressLine2(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Landmark (optional)
          </label>
          <input
            type="text"
            value={landmark}
            onChange={(e) => setLandmark(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
          <input
            type="checkbox"
            checked={isDefault}
            onChange={(e) => setIsDefault(e.target.checked)}
          />
          Set as default delivery address
        </label>
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          <MapPin className="h-3.5 w-3.5" />
          {submitting ? "Saving..." : "Save Delivery Address"}
        </button>
      </div>
    </form>
  );
}

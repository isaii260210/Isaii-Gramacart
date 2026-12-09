import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import type { ApiErrorShape } from "../services/apiClient";
import { lookupPincode } from "../services/geographyApi";
import type { PincodeLookup } from "../types/geography";

const PINCODE_STORAGE_KEY = "gramakart_delivery_pincode";

interface PincodeContextValue {
  pincode: string;
  lookup: PincodeLookup | null;
  checking: boolean;
  error: string | null;
  applyPincode: (code: string) => Promise<void>;
  clearPincode: () => void;
}

const PincodeContext = createContext<PincodeContextValue | null>(null);

export function PincodeProvider({ children }: { children: ReactNode }) {
  const [pincode, setPincode] = useState<string>(() => localStorage.getItem(PINCODE_STORAGE_KEY) || "");
  const [lookup, setLookup] = useState<PincodeLookup | null>(null);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const applyPincode = useCallback(async (rawCode: string) => {
    const cleaned = rawCode.trim();
    if (!cleaned) {
      localStorage.removeItem(PINCODE_STORAGE_KEY);
      setPincode("");
      setLookup(null);
      setError(null);
      return;
    }
    setChecking(true);
    setError(null);
    try {
      const result = await lookupPincode(cleaned);
      setPincode(result.code);
      setLookup(result);
      localStorage.setItem(PINCODE_STORAGE_KEY, result.code);
    } catch (err) {
      setError((err as ApiErrorShape).message || "Invalid or unserviceable PIN code.");
      setLookup(null);
    } finally {
      setChecking(false);
    }
  }, []);

  const clearPincode = useCallback(() => {
    localStorage.removeItem(PINCODE_STORAGE_KEY);
    setPincode("");
    setLookup(null);
    setError(null);
  }, []);

  useEffect(() => {
    if (pincode && !lookup) {
      void applyPincode(pincode);
    }
  }, [pincode, lookup, applyPincode]);

  return (
    <PincodeContext.Provider value={{ pincode, lookup, checking, error, applyPincode, clearPincode }}>
      {children}
    </PincodeContext.Provider>
  );
}

export function usePincode(): PincodeContextValue {
  const ctx = useContext(PincodeContext);
  if (!ctx) {
    throw new Error("usePincode must be used inside PincodeProvider.");
  }
  return ctx;
}

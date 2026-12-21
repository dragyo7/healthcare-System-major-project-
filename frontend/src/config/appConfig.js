const isDemoMode = import.meta.env.VITE_DEMO_MODE === "true";

const isFlagEnabled = (envValue, defaultNonDemo = true) => {
  if (envValue === "true") return true;
  if (envValue === "false") return false;
  return isDemoMode ? false : defaultNonDemo;
};

export const APP_CONFIG = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || "http://localhost:5000",
  supabaseUrl: import.meta.env.VITE_SUPABASE_URL || "",
  supabaseAnonKey: import.meta.env.VITE_SUPABASE_ANON_KEY || "",
  environment: import.meta.env.MODE || "development",
  appName: "CDSS Healthcare",
  defaultSessionDuration: 3600, // seconds
  isDemoMode,
  enablePrescriptionOcr: isFlagEnabled(import.meta.env.VITE_ENABLE_PRESCRIPTION_OCR, true),
  enableSavedRxHistory: isFlagEnabled(import.meta.env.VITE_ENABLE_SAVED_RX_HISTORY, true),
  enableTelehealth: isFlagEnabled(import.meta.env.VITE_ENABLE_TELEHEALTH, true),
  enableGoogleOAuth: isFlagEnabled(import.meta.env.VITE_ENABLE_GOOGLE_OAUTH, true),
};

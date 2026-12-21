import { Capacitor } from "@capacitor/core";
import { Preferences } from "@capacitor/preferences";

// Android can drop WebView localStorage when the app process is killed (Capacitor storage guide), which
// signed users out. On the device the session keys are also kept in native Preferences (SharedPreferences)
// and copied back before the app starts. In a browser both functions do nothing.
const KEYS = ["cdss_token", "cdss_role", "cdss_user", "token", "doctor", "patient_token", "receptionist_token", "receptionist_user"];
const native = Capacitor.isNativePlatform();

export async function restoreSession() {
  if (!native) return;
  for (const key of KEYS) {
    const { value } = await Preferences.get({ key });
    if (value !== null && localStorage.getItem(key) === null) localStorage.setItem(key, value);
  }
}

export function saveSession() {
  if (!native) return Promise.resolve();
  return Promise.all(KEYS.map((key) => {
    const value = localStorage.getItem(key);
    return value === null ? Preferences.remove({ key }) : Preferences.set({ key, value });
  }));
}

/**
 * Formats a clinician display name without duplicating the "Dr." prefix.
 * @param {string | null | undefined} name
 * @param {string} [fallback="Physician"]
 * @returns {string}
 */
export function formatDoctorName(name, fallback = "Physician") {
  const cleaned = String(name || "").trim();
  if (!cleaned) {
    return fallback.startsWith("Dr.") ? fallback : `Dr. ${fallback}`;
  }
  return /^dr\.?\s+/i.test(cleaned) ? cleaned : `Dr. ${cleaned}`;
}

/**
 * Formats a calendar date ("YYYY-MM-DD" from the API) in the user's locale without a time-zone shift.
 * new Date("2026-12-22") is UTC midnight, which is 21 December anywhere west of UTC.
 * @param {string | null | undefined} value
 * @returns {string}
 */
export function formatDate(value) {
  if (!value) return "";
  const [y, m, d] = String(value).split("T")[0].split("-").map(Number);
  if (y && m && d) return new Date(y, m - 1, d).toLocaleDateString();
  const parsed = new Date(value);
  return isNaN(parsed.getTime()) ? "" : parsed.toLocaleDateString();
}

/**
 * Each medicine ever prescribed, once, latest dose first: the list the safety check uses
 * (sanitizePatientContext in cdsBridgeService.js). Prescriptions carry no "stopped" date.
 * @param {Array<{medicines?: Array<{medicine_name: string, dosage?: string}>}>} [prescriptions] newest first
 */
export function recordedMedicines(prescriptions = []) {
  const byName = new Map();
  for (const m of prescriptions.flatMap((rx) => rx.medicines || [])) {
    const name = m.medicine_name?.toLowerCase();
    if (name && !byName.has(name)) byName.set(name, m);
  }
  return [...byName.values()];
}

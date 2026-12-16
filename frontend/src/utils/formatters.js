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

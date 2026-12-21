/**
 * Consultation Service for Appointment-Scoped Telehealth
 * Handles LiveKit token generation, appointment-scoped room binding,
 * and graceful credential status reporting.
 */
let livekitSdk = null;
try {
  livekitSdk = require("livekit-server-sdk");
} catch (_) {
  // Graceful fallback if livekit-server-sdk is unavailable
}

async function generateConsultationToken({
  appointmentId,
  doctorId,
  patientId,
  role,
  identity,
  displayName
}) {
  const isTelehealthPaused =
    process.env.ENABLE_TELEHEALTH === "false" ||
    (process.env.NODE_ENV === "production" && process.env.ENABLE_TELEHEALTH !== "true");

  if (isTelehealthPaused) {
    return {
      success: false,
      configured: false,
      paused: true,
      code: "TELEHEALTH_PAUSED",
      message: "Audio/video teleconsultation is paused for this deployment.",
      consultation_mode: "telehealth_paused",
      appointment_id: Number(appointmentId)
    };
  }

  const apiKey = process.env.LIVEKIT_API_KEY;
  const apiSecret = process.env.LIVEKIT_API_SECRET;
  const livekitUrl = process.env.LIVEKIT_URL;

  const roomName = `teleconsult_appt_${appointmentId}_doc${doctorId}_pat${patientId}`;

  // If credentials are not configured, return clear actionable guidance
  if (!apiKey || !apiSecret || !livekitUrl || !livekitSdk) {
    return {
      success: false,
      configured: false,
      code: "LIVEKIT_CREDENTIALS_MISSING",
      message: "LiveKit video consultation credentials are not configured in environment.",
      required_env: ["LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"],
      consultation_mode: "telehealth_pending_credentials",
      room_name: roomName,
      identity,
      role,
      appointment_id: Number(appointmentId)
    };
  }

  try {
    const { AccessToken } = livekitSdk;
    const at = new AccessToken(apiKey, apiSecret, {
      identity,
      name: displayName || identity,
      ttl: "2h"
    });

    at.addGrant({
      roomJoin: true,
      room: roomName,
      canPublish: true,
      canSubscribe: true,
      canPublishData: true
    });

    const token = await at.toJwt();

    return {
      success: true,
      configured: true,
      token,
      livekit_url: livekitUrl,
      room_name: roomName,
      identity,
      role,
      appointment_id: Number(appointmentId),
      consultation_mode: "livekit_webrtc_active"
    };
  } catch (err) {
    return {
      success: false,
      configured: true,
      code: "LIVEKIT_TOKEN_ERROR",
      message: `Failed to generate LiveKit token: ${err.message}`,
      room_name: roomName,
      identity,
      role,
      appointment_id: Number(appointmentId)
    };
  }
}

function checkConsultationJoinWindow(appointmentDate, startTime, endTime) {
  // Allow test harness to bypass or test window explicitly
  if (process.env.BYPASS_JOIN_WINDOW === "true") {
    return { valid: true };
  }

  if (!appointmentDate || !startTime) {
    return { valid: true };
  }

  const now = new Date();
  let year, month, day;

  if (appointmentDate instanceof Date) {
    year = appointmentDate.getFullYear();
    month = appointmentDate.getMonth() + 1;
    day = appointmentDate.getDate();
  } else {
    const dStr = String(appointmentDate).split("T")[0];
    const parts = dStr.split("-").map(Number);
    if (parts.length === 3 && !isNaN(parts[0])) {
      [year, month, day] = parts;
    } else {
      const d = new Date(appointmentDate);
      if (!isNaN(d.getTime())) {
        year = d.getFullYear();
        month = d.getMonth() + 1;
        day = d.getDate();
      } else {
        return { valid: true };
      }
    }
  }

  const timeParts = String(startTime).split(":").map(Number);
  const startHour = timeParts[0] || 0;
  const startMin = timeParts[1] || 0;

  const apptStart = new Date(year, month - 1, day, startHour, startMin);
  
  // Window opens 15 minutes before scheduled start time
  const windowOpen = new Date(apptStart.getTime() - 15 * 60 * 1000);

  // Window closes 60 minutes after scheduled end time (or 90m after start)
  let windowClose;
  if (endTime) {
    const endParts = String(endTime).split(":").map(Number);
    const endHour = endParts[0] || 0;
    const endMin = endParts[1] || 0;
    const apptEnd = new Date(year, month - 1, day, endHour, endMin);
    windowClose = new Date(apptEnd.getTime() + 60 * 60 * 1000);
  } else {
    windowClose = new Date(apptStart.getTime() + 90 * 60 * 1000);
  }

  if (now < windowOpen) {
    return {
      valid: false,
      code: "JOIN_WINDOW_NOT_OPEN",
      message: `Teleconsultation room is not open yet. Window opens 15 minutes prior to appointment at ${windowOpen.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}.`
    };
  }

  if (now > windowClose) {
    return {
      valid: false,
      code: "JOIN_WINDOW_EXPIRED",
      message: "Teleconsultation window for this appointment has expired."
    };
  }

  return { valid: true };
}

module.exports = {
  generateConsultationToken,
  checkConsultationJoinWindow
};

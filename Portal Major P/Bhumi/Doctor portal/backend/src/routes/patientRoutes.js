const express = require("express");
const { authenticatePatient } = require("../middleware/authMiddleware");
const { cdsRateLimiter } = require("../middleware/rateLimiter");
const {
    getPatientProfile,
    getPatientDashboard,
    getPatientMedicalHistory,
    getPatientPrescriptions,
    getPatientMedications,
    getPatientDischarge,
    getPatientAppointments,
    getAvailableDoctors,
    requestAppointment,
    reschedulePatientAppointment,
    cancelPatientAppointment,
    getPatientConsultationToken,
    evaluatePatientCDS,
    generatePatientPrescriptionPDF
} = require("../controllers/patientController");

const router = express.Router();

/**
 * All routes require JWT authentication with role 'patient'.
 */
router.get("/profile", authenticatePatient, getPatientProfile);
router.get("/dashboard", authenticatePatient, getPatientDashboard);
router.get("/medical-history", authenticatePatient, getPatientMedicalHistory);
router.get("/prescriptions", authenticatePatient, getPatientPrescriptions);
router.get("/prescriptions/:prescriptionId/pdf", authenticatePatient, generatePatientPrescriptionPDF);
router.get("/medications", authenticatePatient, getPatientMedications);
router.get("/discharge", authenticatePatient, getPatientDischarge);
router.get("/appointments", authenticatePatient, getPatientAppointments);
router.get("/doctors", authenticatePatient, getAvailableDoctors);
router.post("/appointments", authenticatePatient, requestAppointment);
router.patch("/appointments/:id/reschedule", authenticatePatient, reschedulePatientAppointment);
router.patch("/appointments/:id/cancel", authenticatePatient, cancelPatientAppointment);
router.post("/appointments/:id/consultation/token", authenticatePatient, getPatientConsultationToken);

/**
 * POST /api/patient/cds
 * Restricted Patient Mode Clinical Decision Support / Health Assistant.
 */
router.post("/cds", authenticatePatient, cdsRateLimiter, evaluatePatientCDS);

module.exports = router;

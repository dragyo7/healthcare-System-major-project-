const express = require("express");
const { authenticateReceptionist } = require("../middleware/authMiddleware");
const {
    getDoctors,
    registerDoctor,
    getPatients,
    registerPatient,
    getAppointments,
    createAppointment,
    rescheduleAppointment,
    updateAppointmentStatus,
    getPendingStaff
} = require("../controllers/receptionistController");

const router = express.Router();

// Enforce receptionist authentication across all administrative endpoints
router.use(authenticateReceptionist);

router.get("/staff/pending", getPendingStaff);
router.get("/doctors", getDoctors);
router.post("/doctors", registerDoctor);
router.get("/patients", getPatients);
router.post("/patients", registerPatient);
router.get("/appointments", getAppointments);
router.post("/appointments", createAppointment);
router.patch("/appointments/:id/reschedule", rescheduleAppointment);
router.patch("/appointments/:id/status", updateAppointmentStatus);

module.exports = router;

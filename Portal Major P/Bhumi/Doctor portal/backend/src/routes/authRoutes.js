const express = require("express");

const {
    doctorLogin,
    doctorSignup,
    patientLogin,
    receptionistLogin,
    patientActivate,
    patientActivateGoogle,
    patientSignup,
    provisionReceptionist,
    receptionistSignup,
    pharmacistSignup,
    pharmacistLogin,
    updateStaffApprovalStatus,
    forgotPassword,
    verifyResetToken,
    resetPassword,
    supabaseLogin,
    getSupabaseLinkStatus,
    linkSupabaseGoogle,
    unlinkSupabaseGoogle
} = require("../controllers/authController");
const { authenticatePatient } = require("../middleware/authMiddleware");
const { authRateLimiter, loginLockout } = require("../middleware/rateLimiter");

const router = express.Router();

router.use(authRateLimiter);

router.post("/doctor/login", loginLockout, doctorLogin);
router.post("/doctor/signup", doctorSignup);
router.post("/patient/login", loginLockout, patientLogin);
router.post("/patient/activate", patientActivate);
router.post("/patient/activate-google", patientActivateGoogle);
router.post("/patient/signup", patientSignup);
router.post("/receptionist/login", loginLockout, receptionistLogin);
router.post("/receptionist/signup", receptionistSignup);
router.post("/receptionist/provision", provisionReceptionist);
router.post("/pharmacist/login", loginLockout, pharmacistLogin);
router.post("/pharmacist/signup", pharmacistSignup);
router.patch("/staff/:userId/approval", updateStaffApprovalStatus);
router.post("/forgot-password", forgotPassword);
router.get("/verify-reset-token", verifyResetToken);
router.post("/reset-password", resetPassword);
router.post("/supabase/login", supabaseLogin);
router.get("/supabase/link", authenticatePatient, getSupabaseLinkStatus);
router.post("/supabase/link", authenticatePatient, linkSupabaseGoogle);
router.delete("/supabase/link", authenticatePatient, unlinkSupabaseGoogle);

module.exports = router;

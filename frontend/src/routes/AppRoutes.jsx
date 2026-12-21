import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { APP_CONFIG } from "../config/appConfig";

// Auth & Access
import Login from "../pages/Auth/Login";
const Signup = lazy(() => import("../pages/Auth/Signup"));
const Activate = lazy(() => import("../pages/Auth/Activate"));
const ForgotPassword = lazy(() => import("../pages/Auth/ForgotPassword"));
const ResetPassword = lazy(() => import("../pages/Auth/ResetPassword"));
const AuthCallback = lazy(() => import("../pages/Auth/AuthCallback"));

// Route Guards & Layouts
import ProtectedRoute from "../components/shared/ProtectedRoute";
import GuestRoute from "../components/shared/GuestRoute";
import RoleGuard from "../components/shared/RoleGuard";
import DashboardLayout from "../layouts/DashboardLayout";

// Doctor Workspace
const DoctorDashboard = lazy(() => import("../pages/Doctor/Dashboard"));
const DoctorPatients = lazy(() => import("../pages/Doctor/Patients"));
const DoctorCDS = lazy(() => import("../pages/Doctor/CDS"));
const DoctorPrescriptions = lazy(() => import("../pages/Doctor/Prescriptions"));
const DoctorDischarge = lazy(() => import("../pages/Doctor/Discharge"));
const DoctorAppointments = lazy(() => import("../pages/Doctor/Appointments"));
const DoctorProfile = lazy(() => import("../pages/Doctor/Profile"));

// Patient Workspace
const PatientDashboard = lazy(() => import("../pages/Patient/Dashboard"));
const PatientAppointments = lazy(() => import("../pages/Patient/Appointments"));
const PatientDischarge = lazy(() => import("../pages/Patient/Discharge"));
const PatientAssistant = lazy(() => import("../pages/Patient/Assistant"));
const PatientPrescriptions = lazy(() => import("../pages/Patient/Prescriptions"));
const PatientMedicalHistory = lazy(() => import("../pages/Patient/MedicalHistory"));
const PatientProfile = lazy(() => import("../pages/Patient/Profile"));

// Receptionist Workspace
const ReceptionistDashboard = lazy(() => import("../pages/Receptionist/Dashboard"));
const ReceptionistPatients = lazy(() => import("../pages/Receptionist/Patients"));
const ReceptionistAppointments = lazy(() => import("../pages/Receptionist/Appointments"));
const ReceptionistDoctors = lazy(() => import("../pages/Receptionist/Doctors"));
const ReceptionistStaffApprovals = lazy(() => import("../pages/Receptionist/StaffApprovals"));

// Knowledge Management (staff with explicit knowledge permissions; checked again by the server)
const KnowledgeWorkspace = lazy(() => import("../pages/Knowledge/Workspace"));

// Error Pages
import NotFound from "../pages/Common/NotFound";
import Unauthorized from "../pages/Common/Unauthorized";
import ServerError from "../pages/Common/ServerError";
const About = lazy(() => import("../pages/Common/About"));
const Home = lazy(() => import("../pages/Common/Home"));

function PageLoading() {
  return (
    <div className="flex items-center justify-center min-h-screen" role="status" aria-label="Loading">
      <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
    </div>
  );
}

function RootRedirect() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary"></div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const role = (user.role || "").toLowerCase();
  if (role === "doctor") return <Navigate to="/doctor" replace />;
  if (role === "patient") return <Navigate to="/patient" replace />;
  if (role === "receptionist") return <Navigate to="/receptionist" replace />;
  if (role === "pharmacist") return <Navigate to="/knowledge" replace />;

  return <Navigate to="/login" replace />;
}

export default function AppRoutes() {
  return (
    <BrowserRouter>
      {/* Each workspace page loads on first visit instead of in one bundle. */}
      <Suspense fallback={<PageLoading />}>
      <Routes>
        {/* Unified Intelligent Root Entry Point */}
        <Route path="/" element={<RootRedirect />} />

        {/* Public & Guest Authentication Entry Points */}
        <Route
          path="/login"
          element={
            <GuestRoute>
              <Login />
            </GuestRoute>
          }
        />
        <Route
          path="/activate"
          element={
            <GuestRoute>
              <Activate />
            </GuestRoute>
          }
        />
        <Route path="/about" element={<About />} />
        <Route path="/home" element={<Home />} />
        <Route path="/cds" element={<Navigate to="/" replace />} />
        {!APP_CONFIG.enablePrescriptionOcr && (
          <>
            <Route path="/ocr" element={<Navigate to="/doctor/prescriptions" replace />} />
            <Route path="/doctor/ocr" element={<Navigate to="/doctor/prescriptions" replace />} />
            <Route path="/doctor/prescriptions/ocr" element={<Navigate to="/doctor/prescriptions" replace />} />
          </>
        )}
        <Route
          path="/signup"
          element={
            <GuestRoute>
              <Signup />
            </GuestRoute>
          }
        />
        <Route
          path="/forgot-password"
          element={
            <GuestRoute>
              <ForgotPassword />
            </GuestRoute>
          }
        />
        <Route
          path="/reset-password"
          element={
            <GuestRoute>
              <ResetPassword />
            </GuestRoute>
          }
        />
        <Route path="/auth/callback" element={<AuthCallback />} />

        {/* ------------------------------------------------------------- */}
        {/* DOCTOR WORKSPACE: CLINICAL CDS & EHR MANAGEMENT               */}
        {/* ------------------------------------------------------------- */}
        <Route
          path="/doctor"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorDashboard />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/patients"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorPatients />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/cds"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorCDS />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/prescriptions"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorPrescriptions />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/discharge"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorDischarge />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/appointments"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorAppointments />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/profile"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor"]}>
                <DashboardLayout role="doctor">
                  <DoctorProfile />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />

        <Route
          path="/knowledge"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["doctor", "pharmacist", "receptionist"]}>
                <DashboardLayout>
                  <KnowledgeWorkspace />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />

        {/* ------------------------------------------------------------- */}
        {/* PATIENT WORKSPACE: POST-DISCHARGE CARE & ASSISTANT           */}
        {/* ------------------------------------------------------------- */}
        <Route
          path="/patient"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientDashboard />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/appointments"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientAppointments />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/discharge"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientDischarge />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/assistant"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientAssistant />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/cds"
          element={<Navigate to="/patient/assistant" replace />}
        />
        <Route
          path="/patient/prescriptions"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientPrescriptions />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/history"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientMedicalHistory />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/profile"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["patient"]}>
                <DashboardLayout role="patient">
                  <PatientProfile />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />

        {/* ------------------------------------------------------------- */}
        {/* RECEPTIONIST WORKSPACE: ADMINISTRATIVE FRONT DESK COORDINATION */}
        {/* ------------------------------------------------------------- */}
        <Route
          path="/receptionist"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["receptionist"]}>
                <DashboardLayout role="receptionist">
                  <ReceptionistDashboard />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/receptionist/patients"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["receptionist"]}>
                <DashboardLayout role="receptionist">
                  <ReceptionistPatients />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/receptionist/appointments"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["receptionist"]}>
                <DashboardLayout role="receptionist">
                  <ReceptionistAppointments />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/receptionist/doctors"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["receptionist"]}>
                <DashboardLayout role="receptionist">
                  <ReceptionistDoctors />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />
        <Route
          path="/receptionist/staff"
          element={
            <ProtectedRoute>
              <RoleGuard allowedRoles={["receptionist"]}>
                <DashboardLayout role="receptionist">
                  <ReceptionistStaffApprovals />
                </DashboardLayout>
              </RoleGuard>
            </ProtectedRoute>
          }
        />

        {/* Error Pages */}
        <Route path="/unauthorized" element={<Unauthorized />} />
        <Route path="/server-error" element={<ServerError />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
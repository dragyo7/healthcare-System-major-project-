import React, { useState, useEffect } from "react";
import { receptionistApi } from "../../api/receptionistApi";
import { useLanguage } from "../../contexts/LanguageContext";
import { formatDoctorName } from "../../utils/formatters";
import {
  Calendar,
  Clock,
  User,
  Plus,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  X,
  Loader2,
  Filter,
} from "lucide-react";

const formatDateSafe = (dStr) => {
  if (!dStr) return "";
  const clean = String(dStr).split("T")[0];
  const parts = clean.split("-");
  if (parts.length === 3) {
    return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])).toLocaleDateString();
  }
  return new Date(dStr).toLocaleDateString();
};

export default function ReceptionistAppointments() {
  const { t } = useLanguage();
  const [appointments, setAppointments] = useState([]);
  const [patients, setPatients] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [showModal, setShowModal] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const [rescheduleModal, setRescheduleModal] = useState({
    open: false,
    appointment: null,
    newDate: "",
    newStartTime: "10:00:00",
    error: "",
    submitting: false,
  });

  const [formData, setFormData] = useState({
    patient_id: "",
    doctor_id: "",
    appointment_date: new Date().toISOString().split("T")[0],
    start_time: "10:00:00",
    reason: "General Consultation",
  });

  const loadData = async () => {
    try {
      setLoading(true);
      setError("");
      const [apptList, patList, docList] = await Promise.all([
        receptionistApi.getAppointments(),
        receptionistApi.getPatients(),
        receptionistApi.getDoctors(),
      ]);
      setAppointments(apptList);
      setPatients(patList);
      setDoctors(docList);
      if (patList.length > 0 && !formData.patient_id) {
        setFormData((prev) => ({ ...prev, patient_id: patList[0].patient_id }));
      }
      if (docList.length > 0 && !formData.doctor_id) {
        setFormData((prev) => ({ ...prev, doctor_id: docList[0].doctor_id }));
      }
    } catch (err) {
      setError(err.message || "Failed to load appointments data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    if (!showModal && !rescheduleModal.open) return;
    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setShowModal(false);
        setRescheduleModal((prev) => ({ ...prev, open: false }));
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [showModal, rescheduleModal.open]);

  const handleStatusChange = async (appointmentId, newStatus) => {
    try {
      await receptionistApi.updateAppointmentStatus(appointmentId, newStatus);
      setAppointments((prev) =>
        prev.map((a) => (a.appointment_id === appointmentId ? { ...a, status: newStatus } : a))
      );
    } catch (err) {
      alert("Failed to update status: " + err.message);
    }
  };

  const handleRescheduleSubmit = async (e) => {
    e.preventDefault();
    if (!rescheduleModal.appointment) return;
    setRescheduleModal((prev) => ({ ...prev, submitting: true, error: "" }));

    try {
      await receptionistApi.rescheduleAppointment(rescheduleModal.appointment.appointment_id, {
        appointment_date: rescheduleModal.newDate,
        start_time: rescheduleModal.newStartTime,
      });
      setRescheduleModal({ open: false, appointment: null, newDate: "", newStartTime: "10:00:00", error: "", submitting: false });
      loadData();
    } catch (err) {
      setRescheduleModal((prev) => ({
        ...prev,
        submitting: false,
        error: err.message || "Failed to reschedule appointment.",
      }));
    }
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    setFormError("");
    setSubmitting(true);

    try {
      await receptionistApi.createAppointment({
        ...formData,
        patient_id: parseInt(formData.patient_id),
        doctor_id: parseInt(formData.doctor_id),
      });
      setShowModal(false);
      loadData();
    } catch (err) {
      setFormError(err.message || "Failed to schedule appointment.");
    } finally {
      setSubmitting(false);
    }
  };

  const filtered = appointments.filter((a) => {
    if (statusFilter === "all") return true;
    return (a.status || "").toLowerCase() === statusFilter.toLowerCase();
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <Calendar className="w-6 h-6 text-primary" />
            {t("Front Desk Appointment Management")}
          </h1>
          <p className="text-sm text-muted-foreground">
            {t("Patient Consultation Requests")}
          </p>
        </div>

        <button
          onClick={() => setShowModal(true)}
          className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-primary text-primary-foreground font-semibold text-sm hover:bg-primary/90 transition shadow-sm w-fit"
        >
          <Plus className="w-4 h-4" />
          {t("Schedule New Appointment")}
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-sm flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Pending Requests Alert Banner */}
      {appointments.filter((a) => (a.status || "").toLowerCase() === "pending").length > 0 && (
        <div className="flex items-center gap-2 p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl text-xs text-amber-800 dark:text-amber-300 font-medium">
          <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
          <span>
            {appointments.filter((a) => (a.status || "").toLowerCase() === "pending").length} {t("patient consultation request(s) awaiting administrative review.")}
          </span>
          <button
            onClick={() => setStatusFilter("pending")}
            className="ml-auto underline font-bold cursor-pointer hover:text-amber-900 dark:hover:text-amber-200"
          >
            {t("Review Pending Queue")}
          </button>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-border pb-2 text-xs">
        <span className="font-semibold text-muted-foreground flex items-center gap-1 mr-2">
          <Filter className="w-3.5 h-3.5" />
          {t("Filter by Status")}:
        </span>
        {["all", "pending", "confirmed", "scheduled", "completed", "cancelled", "rejected"].map((st) => (
          <button
            key={st}
            onClick={() => setStatusFilter(st)}
            className={`px-3 py-1.5 rounded-lg font-semibold uppercase text-[11px] transition cursor-pointer ${
              statusFilter === st
                ? "bg-primary text-primary-foreground shadow-xs"
                : "bg-muted/50 hover:bg-muted text-muted-foreground"
            }`}
          >
            {st === "all" ? t("All Appointments") : t(st.charAt(0).toUpperCase() + st.slice(1)) || st}
          </button>
        ))}
      </div>

      {/* Appointments List */}
      <div className="rounded-xl border border-border bg-card shadow-sm overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center p-12 space-y-3">
            <Loader2 className="w-6 h-6 animate-spin text-primary" />
            <span className="text-xs text-muted-foreground ml-2">{t("Loading...")}</span>
          </div>
        ) : filtered.length === 0 ? (
          <div className="p-12 text-center text-xs text-muted-foreground">
            {t("No appointments found.")}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-muted/50 text-muted-foreground uppercase text-[11px] font-semibold border-b border-border">
                <tr>
                  <th className="py-3 px-4">Booking ID</th>
                  <th className="py-3 px-4">{t("Patient Name")}</th>
                  <th className="py-3 px-4">{t("Physician")}</th>
                  <th className="py-3 px-4">{t("Appointment Date")}</th>
                  <th className="py-3 px-4">{t("Reason for Visit")}</th>
                  <th className="py-3 px-4">{t("Status")}</th>
                  <th className="py-3 px-4 text-right">{t("Action")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {filtered.map((a) => (
                  <tr key={a.appointment_id} className="hover:bg-muted/20 transition">
                    <td className="py-3 px-4 font-mono font-bold text-primary">#{a.appointment_id}</td>
                    <td className="py-3 px-4 font-semibold text-foreground">
                      {a.patient_name || `Patient #${a.patient_id}`}
                    </td>
                    <td className="py-3 px-4 text-muted-foreground">
                      {formatDoctorName(a.doctor_name, "Specialist")}
                    </td>
                    <td className="py-3 px-4 text-muted-foreground">
                      {formatDateSafe(a.appointment_date)} at {a.start_time || "10:00"}
                    </td>
                    <td className="py-3 px-4 text-foreground font-medium">{a.reason || "General Consult"}</td>
                    <td className="py-3 px-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                        a.status === "confirmed" ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30" :
                        a.status === "scheduled" ? "bg-blue-500/15 text-blue-700 dark:text-blue-300 border border-blue-500/30" :
                        a.status === "pending" ? "bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30" :
                        a.status === "completed" ? "bg-slate-500/15 text-slate-700 dark:text-slate-300 border border-slate-500/30" :
                        a.status === "cancelled" || a.status === "rejected" ? "bg-destructive/15 text-destructive border border-destructive/30" :
                        "bg-primary/10 text-primary"
                      }`}>
                        {t(a.status.charAt(0).toUpperCase() + a.status.slice(1)) || a.status || "scheduled"}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right space-x-1.5">
                      {(a.status || "").toLowerCase() === "pending" && (
                        <>
                          <button
                            onClick={() => handleStatusChange(a.appointment_id, "confirmed")}
                            className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-[11px] transition shadow-xs cursor-pointer"
                            title={t("Approve and confirm consultation")}
                          >
                            {t("Approve")}
                          </button>
                          <button
                            onClick={() => handleStatusChange(a.appointment_id, "rejected")}
                            className="px-2.5 py-1 rounded bg-rose-600/15 hover:bg-rose-600/25 text-rose-700 dark:text-rose-400 font-semibold text-[11px] transition cursor-pointer"
                            title={t("Reject consultation request")}
                          >
                            {t("Reject")}
                          </button>
                        </>
                      )}
                      {["scheduled", "confirmed"].includes((a.status || "").toLowerCase()) && (
                        <>
                          <button
                            onClick={() =>
                              setRescheduleModal({
                                open: true,
                                appointment: a,
                                newDate: a.appointment_date ? new Date(a.appointment_date).toISOString().split("T")[0] : "",
                                newStartTime: a.start_time || "10:00:00",
                                error: "",
                                submitting: false,
                              })
                            }
                            className="px-2 py-1 rounded bg-blue-500/10 hover:bg-blue-500/20 text-blue-600 font-semibold text-[11px] transition cursor-pointer"
                            title={t("Reschedule consultation slot")}
                          >
                            {t("Reschedule")}
                          </button>
                          <button
                            onClick={() => handleStatusChange(a.appointment_id, "completed")}
                            className="px-2 py-1 rounded bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-600 font-semibold text-[11px] transition cursor-pointer"
                            title={t("Mark Completed")}
                          >
                            {t("Completed")}
                          </button>
                          <button
                            onClick={() => handleStatusChange(a.appointment_id, "cancelled")}
                            className="px-2 py-1 rounded bg-destructive/10 hover:bg-destructive/20 text-destructive font-semibold text-[11px] transition cursor-pointer"
                            title={t("Cancel Appointment")}
                          >
                            {t("Cancel")}
                          </button>
                        </>
                      )}
                      {["completed", "cancelled", "rejected"].includes((a.status || "").toLowerCase()) && (
                        <span className="text-[11px] text-muted-foreground italic">No actions</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Booking Modal */}
      {showModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 overflow-y-auto"
          role="dialog"
          aria-modal="true"
          aria-labelledby="booking-modal-title"
        >
          {/* Dedicated backdrop layer behind dialog */}
          <div
            className="fixed inset-0 bg-slate-950/70 backdrop-blur-sm transition-opacity"
            onClick={() => setShowModal(false)}
            aria-hidden="true"
          />

          {/* Opaque readable dialog surface rendered above backdrop */}
          <div className="relative z-10 w-full max-w-lg my-auto rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-2xl p-6 sm:p-7 space-y-5">
            <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
              <h2 id="booking-modal-title" className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Calendar className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
                Schedule Consultation Appointment
              </h2>
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="p-1.5 rounded-lg text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                aria-label="Close dialog"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {formError && (
              <div className="p-3.5 rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/50 text-red-700 dark:text-red-300 text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 text-red-600 dark:text-red-400" />
                <span className="font-medium">{formError}</span>
              </div>
            )}

            <form onSubmit={handleCreate} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                  Select Patient *
                </label>
                <select
                  required
                  value={formData.patient_id}
                  onChange={(e) => setFormData({ ...formData, patient_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                >
                  {patients.map((p) => (
                    <option key={p.patient_id} value={p.patient_id}>
                      {p.full_name || p.name} (#{p.patient_id}) - {p.phone}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                  Select Physician *
                </label>
                <select
                  required
                  value={formData.doctor_id}
                  onChange={(e) => setFormData({ ...formData, doctor_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                >
                  {doctors.map((d) => (
                    <option key={d.doctor_id} value={d.doctor_id}>
                      {formatDoctorName(d.name)} ({d.specialization || "Clinical Specialist"})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    Appointment Date *
                  </label>
                  <input
                    type="date"
                    required
                    value={formData.appointment_date}
                    onChange={(e) => setFormData({ ...formData, appointment_date: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                  />
                </div>

                <div>
                  <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    Consultation Time *
                  </label>
                  <input
                    type="time"
                    required
                    value={formData.start_time}
                    onChange={(e) => setFormData({ ...formData, start_time: e.target.value })}
                    className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                  />
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-800 dark:text-slate-200 mb-1">
                  Clinical Reason / Chief Complaint
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Follow-up consultation, Routine BP check"
                  value={formData.reason}
                  onChange={(e) => setFormData({ ...formData, reason: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-medium"
                />
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-slate-200 dark:border-slate-800">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 font-semibold transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="flex items-center gap-2 px-5 py-2 rounded-lg bg-indigo-600 text-white font-semibold hover:bg-indigo-700 dark:bg-indigo-500 dark:hover:bg-indigo-600 transition shadow-sm disabled:opacity-50"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      Scheduling...
                    </>
                  ) : (
                    "Confirm Booking"
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reschedule Modal */}
      {rescheduleModal.open && rescheduleModal.appointment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-in fade-in duration-150">
          <div className="bg-card w-full max-w-md rounded-2xl border border-border p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <h2 className="text-lg font-bold text-foreground flex items-center gap-2">
                <Calendar className="w-5 h-5 text-primary" />
                {t("Reschedule Consultation")} #{rescheduleModal.appointment.appointment_id}
              </h2>
              <button
                onClick={() => setRescheduleModal((prev) => ({ ...prev, open: false }))}
                className="p-1 rounded-lg text-muted-foreground hover:bg-muted transition"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-3 bg-muted/40 rounded-xl space-y-1 text-xs">
              <p className="font-semibold text-foreground">
                {t("Patient")}: {rescheduleModal.appointment.patient_name || `Patient #${rescheduleModal.appointment.patient_id}`}
              </p>
              <p className="text-muted-foreground">
                {t("Physician")}: {formatDoctorName(rescheduleModal.appointment.doctor_name, "Specialist")}
              </p>
              <p className="text-[11px] text-primary/80 font-medium">
                Clinic Operating Hours: 09:00 - 17:00 (Mon - Sat)
              </p>
            </div>

            {rescheduleModal.error && (
              <div className="p-3 rounded-lg bg-destructive/10 border border-destructive/20 text-destructive text-xs flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{rescheduleModal.error}</span>
              </div>
            )}

            <form onSubmit={handleRescheduleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-muted-foreground uppercase mb-1">
                  {t("New Appointment Date")}
                </label>
                <input
                  type="date"
                  required
                  value={rescheduleModal.newDate}
                  min={new Date().toISOString().split("T")[0]}
                  onChange={(e) =>
                    setRescheduleModal((prev) => ({ ...prev, newDate: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground text-xs focus:ring-2 focus:ring-primary focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-muted-foreground uppercase mb-1">
                  {t("New Start Time")} (09:00 - 17:00)
                </label>
                <select
                  value={rescheduleModal.newStartTime}
                  onChange={(e) =>
                    setRescheduleModal((prev) => ({ ...prev, newStartTime: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-lg border border-border bg-background text-foreground text-xs focus:ring-2 focus:ring-primary focus:outline-none"
                >
                  <option value="09:00:00">09:00 AM</option>
                  <option value="09:30:00">09:30 AM</option>
                  <option value="10:00:00">10:00 AM</option>
                  <option value="10:30:00">10:30 AM</option>
                  <option value="11:00:00">11:00 AM</option>
                  <option value="11:30:00">11:30 AM</option>
                  <option value="12:00:00">12:00 PM</option>
                  <option value="12:30:00">12:30 PM</option>
                  <option value="14:00:00">02:00 PM</option>
                  <option value="14:30:00">02:30 PM</option>
                  <option value="15:00:00">03:00 PM</option>
                  <option value="15:30:00">03:30 PM</option>
                  <option value="16:00:00">04:00 PM</option>
                  <option value="16:30:00">04:30 PM</option>
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setRescheduleModal((prev) => ({ ...prev, open: false }))}
                  className="px-3 py-1.5 rounded-lg border border-border hover:bg-muted text-xs font-semibold transition"
                >
                  {t("Cancel")}
                </button>
                <button
                  type="submit"
                  disabled={rescheduleModal.submitting}
                  className="px-4 py-1.5 rounded-lg bg-primary text-primary-foreground text-xs font-semibold hover:bg-primary/90 transition shadow-xs disabled:opacity-50 flex items-center gap-1.5"
                >
                  {rescheduleModal.submitting ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      {t("Rescheduling...")}
                    </>
                  ) : (
                    t("Confirm Reschedule")
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

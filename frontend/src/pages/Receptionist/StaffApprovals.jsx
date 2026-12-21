import { useState, useEffect } from "react";
import { receptionistApi } from "../../api/receptionistApi";
import { useLanguage } from "../../contexts/LanguageContext";
import { UserCheck, Mail, Phone, Award, AlertTriangle, Loader2, Check, X } from "lucide-react";

// Doctors and pharmacists who signed up wait here until a receptionist approves or rejects them (DEC-095)
export default function ReceptionistStaffApprovals() {
  const { t } = useLanguage();
  const [staff, setStaff] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);
  const [done, setDone] = useState("");

  useEffect(() => {
    receptionistApi
      .getPendingStaff()
      .then(setStaff, (err) => setError(err.message || "Failed to load pending staff."))
      .finally(() => setLoading(false));
  }, []);

  const decide = async (person, status) => {
    if (status === "revoked" && !window.confirm(`Reject ${person.full_name}? They will not be able to sign in.`)) return;
    setBusyId(person.user_id);
    setError("");
    try {
      await receptionistApi.setStaffStatus(person.user_id, status);
      setStaff((prev) => prev.filter((s) => s.user_id !== person.user_id));
      setDone(`${person.full_name} ${status === "approved" ? "approved" : "rejected"}.`);
    } catch (err) {
      setError(err.message || "Could not update this account.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-4">
        <h1 className="text-2xl font-bold tracking-tight text-foreground flex items-center gap-2">
          <UserCheck className="w-6 h-6 text-primary" />
          {t("Staff Approvals")}
        </h1>
        <p className="text-sm text-muted-foreground">
          Doctors and pharmacists who signed up cannot sign in until approved. Check the licence number against the
          registration certificate before approving.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-4 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-sm flex items-center gap-3">
          <AlertTriangle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {done && (
        <div role="status" className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-400 text-sm">
          {done}
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center p-12">
          <Loader2 className="w-6 h-6 animate-spin text-primary" />
          <span className="text-xs text-muted-foreground ml-2">Loading pending accounts...</span>
        </div>
      ) : staff.length === 0 ? (
        <div className="rounded-xl border border-border bg-card p-12 text-center text-sm text-muted-foreground">
          No accounts are waiting for approval.
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {staff.map((s) => (
            <div key={s.user_id} className="rounded-xl border border-border bg-card p-5 shadow-xs space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="font-bold text-foreground">{s.full_name}</h3>
                  <p className="text-xs text-muted-foreground">
                    Signed up {s.created_at ? new Date(s.created_at).toLocaleString() : "—"}
                  </p>
                </div>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-amber-500/10 text-amber-700 dark:text-amber-400 border border-amber-500/20">
                  {s.role}
                </span>
              </div>

              <div className="space-y-1.5 text-xs text-muted-foreground">
                <div className="flex items-center gap-2"><Mail className="w-3.5 h-3.5 text-primary shrink-0" />{s.email}</div>
                {s.phone && <div className="flex items-center gap-2"><Phone className="w-3.5 h-3.5 text-primary shrink-0" />{s.phone}</div>}
                {s.role === "doctor" && (
                  <div className="flex items-center gap-2">
                    <Award className="w-3.5 h-3.5 text-primary shrink-0" />
                    <span>
                      Licence <strong className="text-foreground">{s.license_number || "not given"}</strong>
                      {s.specialization ? ` · ${s.specialization}` : ""}
                      {s.qualification ? ` · ${s.qualification}` : ""}
                    </span>
                  </div>
                )}
              </div>

              <div className="flex gap-2 pt-2 border-t border-border/60">
                <button
                  type="button"
                  disabled={busyId === s.user_id}
                  onClick={() => decide(s, "approved")}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary text-primary-foreground text-xs font-semibold hover:bg-primary/90 disabled:opacity-50 cursor-pointer"
                >
                  {busyId === s.user_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
                  Approve
                </button>
                <button
                  type="button"
                  disabled={busyId === s.user_id}
                  onClick={() => decide(s, "revoked")}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-destructive/30 text-destructive text-xs font-semibold hover:bg-destructive/10 disabled:opacity-50 cursor-pointer"
                >
                  <X className="w-3.5 h-3.5" />
                  Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

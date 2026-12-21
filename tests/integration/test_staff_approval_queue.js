/**
 * test_staff_approval_queue.js
 *
 * Staff approval screen backend (DEC-095):
 * 1. A doctor and a pharmacist who sign up appear in GET /api/receptionist/staff/pending, without passwords
 * 2. Patients and doctors cannot read the queue (403)
 * 3. Approving through PATCH /api/auth/staff/:id/approval with a receptionist session removes them from the queue
 * 4. The approved pharmacist can sign in; a rejected (revoked) doctor cannot
 */

const { httpRequest, generateToken, mysql, DB_CONFIG } = require("./testHelper");

const PORT = 5000;  // testHelper maps 5000 to TEST_EXPRESS_PORT
let failures = 0;
function check(name, ok, detail = "") {
  console.log(`${ok ? "  ✓" : "  ✗"} ${name}${detail ? ` — ${detail}` : ""}`);
  if (!ok) failures++;
}

async function run() {
  console.log("=== STAFF APPROVAL QUEUE ===\n");
  const db = await mysql.createConnection(DB_CONFIG);
  const stamp = Date.now();
  const pharmEmail = `test.pharm.${stamp}@hospital.org`;
  const docEmail = `test.doc.pending.${stamp}@hospital.org`;
  const password = "PendingStaff#2026";
  const rec = { Authorization: `Bearer ${generateToken({ user_id: 3, role: "receptionist", email: "receptionist@gmail.com" })}` };

  try {
    const p = await httpRequest({ port: PORT, path: "/api/auth/pharmacist/signup", method: "POST" },
      { full_name: "Test Pending Pharmacist", email: pharmEmail, password, phone: "+91 98200 00001", terms_accepted: true });
    const d = await httpRequest({ port: PORT, path: "/api/auth/doctor/signup", method: "POST" },
      { full_name: "Dr. Test Pending", email: docEmail, password, phone: "+91 98200 00002", specialization: "Cardiology",
        qualification: "MBBS, MD", license_number: `LIC-PEND-${stamp}`, experience_years: 4, terms_accepted: true });
    check("signups accepted", [200, 201].includes(p.status) && [200, 201].includes(d.status), `${p.status}/${d.status}`);

    const list = await httpRequest({ port: PORT, path: "/api/receptionist/staff/pending", method: "GET", headers: rec });
    const staff = (list.data && list.data.staff) || [];
    const pharm = staff.find((s) => s.email === pharmEmail);
    const doc = staff.find((s) => s.email === docEmail);
    check("queue lists both applicants", list.status === 200 && pharm && doc, `status ${list.status}, ${staff.length} pending`);
    check("doctor entry carries the license number", doc && doc.license_number === `LIC-PEND-${stamp}`);
    check("no password hashes in the queue", !list.raw.includes("$2"), "");

    for (const [role, id] of [["patient", 2], ["doctor", 1]]) {
      const r = await httpRequest({ port: PORT, path: "/api/receptionist/staff/pending", method: "GET",
        headers: { Authorization: `Bearer ${generateToken({ user_id: id, role, email: "x@y.z" })}` } });
      check(`${role} cannot read the queue`, r.status === 401 || r.status === 403, `status ${r.status}`);
    }

    if (pharm && doc) {
      const a = await httpRequest({ port: PORT, path: `/api/auth/staff/${pharm.user_id}/approval`, method: "PATCH", headers: rec }, { status: "approved" });
      const r = await httpRequest({ port: PORT, path: `/api/auth/staff/${doc.user_id}/approval`, method: "PATCH", headers: rec }, { status: "revoked" });
      check("receptionist approves and rejects", a.status === 200 && r.status === 200, `${a.status}/${r.status}`);

      const after = await httpRequest({ port: PORT, path: "/api/receptionist/staff/pending", method: "GET", headers: rec });
      const left = ((after.data && after.data.staff) || []).filter((s) => [pharmEmail, docEmail].includes(s.email));
      check("decided accounts leave the queue", after.status === 200 && left.length === 0, `${left.length} left`);

      const pl = await httpRequest({ port: PORT, path: "/api/auth/pharmacist/login", method: "POST" }, { email: pharmEmail, password });
      const dl = await httpRequest({ port: PORT, path: "/api/auth/doctor/login", method: "POST" }, { email: docEmail, password });
      check("approved pharmacist can sign in", pl.status === 200 && pl.data.token, `status ${pl.status}`);
      check("rejected doctor cannot sign in", dl.status === 403, `status ${dl.status}`);
    }
  } finally {
    const [rows] = await db.execute("SELECT user_id FROM users WHERE email IN (?, ?)", [pharmEmail, docEmail]);
    for (const { user_id } of rows) {
      await db.execute("DELETE FROM doctors WHERE user_id = ?", [user_id]);
      await db.execute("DELETE FROM users WHERE user_id = ?", [user_id]);
    }
    await db.end();
  }
  console.log(failures ? `\nFAILED: ${failures}` : "\nALL PASSED");
  process.exit(failures ? 1 : 0);
}

run().catch((e) => { console.error(e); process.exit(1); });

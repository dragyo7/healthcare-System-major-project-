/**
 * test_doctor_schedule_hours.js (DEC-096)
 * Doctor schedule entries: start must be before end; entries outside clinic hours
 * (Mon–Sat 09:00–17:00) are saved as not available, inside ones as available.
 */
const { httpRequest, generateToken } = require("./testHelper");

const PORT = 5000;
let failures = 0;
const check = (name, ok, detail = "") => { console.log(`${ok ? "  ✓" : "  ✗"} ${name}${detail ? ` — ${detail}` : ""}`); if (!ok) failures++; };

async function run() {
  console.log("=== DOCTOR SCHEDULE CLINIC HOURS ===\n");
  const doc = { Authorization: `Bearer ${generateToken({ user_id: 1, role: "doctor", email: "doctor@gmail.com" })}` };
  const created = [];
  const add = async (day_of_week, start_time, end_time) => {
    const r = await httpRequest({ port: PORT, path: "/api/doctor/schedule", method: "POST", headers: doc },
      { day_of_week, start_time, end_time, activity_type: "Test activity DEC-096", location: "Test room" });
    if (r.data && r.data.schedule_id) created.push(r.data.schedule_id);
    return r;
  };
  try {
    const backwards = await add("Monday", "15:00", "10:00");
    check("end before start is rejected", backwards.status === 400, `status ${backwards.status}`);
    const inside = await add("Tuesday", "10:00", "12:00");
    const sunday = await add("Sunday", "10:00", "12:00");
    const evening = await add("Wednesday", "16:00", "19:00");
    check("valid entries are saved", [inside, sunday, evening].every((r) => r.status === 201));

    const list = await httpRequest({ port: PORT, path: "/api/doctor/schedule", method: "GET", headers: doc });
    const byId = Object.fromEntries(((list.data && list.data.schedule) || []).map((s) => [s.schedule_id, s]));
    const avail = (r) => byId[r.data && r.data.schedule_id] && Boolean(byId[r.data.schedule_id].available);
    check("inside clinic hours is available", avail(inside) === true);
    check("Sunday is not available", avail(sunday) === false);
    check("past 17:00 is not available", avail(evening) === false);
  } finally {
    for (const id of created) await httpRequest({ port: PORT, path: `/api/doctor/schedule/${id}`, method: "DELETE", headers: doc });
  }
  console.log(failures ? `\nFAILED: ${failures}` : "\nALL PASSED");
  process.exit(failures ? 1 : 0);
}
run().catch((e) => { console.error(e); process.exit(1); });

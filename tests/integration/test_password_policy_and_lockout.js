/**
 * test_password_policy_and_lockout.js (DEC-097)
 * The server refuses short, common and service-name passwords at sign-up, and locks one account
 * (not others) after repeated failed sign-ins.
 */
const { httpRequest, mysql, DB_CONFIG } = require("./testHelper");

const PORT = 5000;
let failures = 0;
const check = (name, ok, detail = "") => { console.log(`${ok ? "  ✓" : "  ✗"} ${name}${detail ? ` — ${detail}` : ""}`); if (!ok) failures++; };
const signup = (email, password) => httpRequest({ port: PORT, path: "/api/auth/patient/signup", method: "POST" },
  { full_name: "Policy Test Patient", email, password, phone: "9820000004", terms_accepted: true });

async function run() {
  console.log("=== PASSWORD POLICY & ACCOUNT LOCKOUT ===\n");
  const stamp = Date.now();
  const email = `policy.${stamp}@example.test`;
  const db = await mysql.createConnection(DB_CONFIG);
  try {
    for (const [label, pw] of [["8-character", "patient1"], ["common", "passwordpassword"], ["service name", "my healthcare phrase here"]]) {
      const r = await signup(`${label.replace(/\W/g, "")}.${email}`, pw);
      check(`${label} password refused`, r.status === 400, `${r.status} ${r.data && r.data.message}`);
    }
    const ok = await signup(email, "amber kettle moonlight");
    check("15+ character phrase accepted", [200, 201].includes(ok.status), `status ${ok.status}`);

    const login = (pw) => httpRequest({ port: PORT, path: "/api/auth/patient/login", method: "POST" }, { email, password: pw });
    const statuses = [];
    for (let i = 0; i < 10; i++) statuses.push((await login("wrong password attempt")).status);
    check("ten wrong passwords return 401", statuses.every((s) => s === 401), statuses.join(","));
    const locked = await login("amber kettle moonlight");
    check("account locked even with the right password", locked.status === 429 && locked.data.error === "ACCOUNT_TEMPORARILY_LOCKED", `status ${locked.status}`);
    const other = await httpRequest({ port: PORT, path: "/api/auth/patient/login", method: "POST" }, { email: "aarav@gmail.com", password: "patient123" });
    check("other accounts still sign in", other.status === 200, `status ${other.status}`);
  } finally {
    const [rows] = await db.execute("SELECT user_id FROM users WHERE email LIKE ?", [`%policy.${stamp}@example.test`]);
    for (const { user_id } of rows) {
      await db.execute("DELETE FROM patients WHERE user_id = ?", [user_id]);
      await db.execute("DELETE FROM users WHERE user_id = ?", [user_id]);
    }
    await db.end();
  }
  console.log(failures ? `\nFAILED: ${failures}` : "\nALL PASSED");
  process.exit(failures ? 1 : 0);
}
run().catch((e) => { console.error(e); process.exit(1); });

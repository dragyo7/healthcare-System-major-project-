// Operator-only setup that has no screen (staff approval, knowledge grants), against the TEST backend on 5001.
//   OPERATOR_SECRET=... node tests/android/operator_setup.js approve <email> | grant <email> <permission> [scope qualification]
const BASE = "http://127.0.0.1:5001/api";
const OP = process.env.OPERATOR_SECRET;
const S = process.argv.slice(2);
const call = async (method, path, body) => {
    const r = await fetch(BASE + path, { method, headers: { "Content-Type": "application/json", "x-operator-secret": OP }, body: body && JSON.stringify(body) });
    return { status: r.status, data: await r.json().catch(() => null) };
};
(async () => {
    if (S[0] === "approve") console.log(JSON.stringify(await call("PATCH", `/auth/staff/${S[1]}/approval`, { status: "approved" })));
    if (S[0] === "grant") console.log(JSON.stringify(await call("POST", "/knowledge/grants", { user_id: Number(S[1]), permission: S[2], review_scope: S[3], qualification: S[4] })));
})();

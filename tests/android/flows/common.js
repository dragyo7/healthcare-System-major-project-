// Shared steps. Accounts are the synthetic ones seeded by scripts/seed_disposable_test_db.js (test database only).
const ACCOUNTS = {
    doctor: ["doctor@gmail.com", "doctor123", "Doctor"],
    receptionist: ["receptionist@gmail.com", "receptionist123", "Reception"],
    patient: ["aarav@gmail.com", "patient123", "Patient"],
};
async function login(a, role, creds) {
    const [email, password, card] = creds || ACCOUNTS[role];
    if (!(await a.url()).startsWith("/login")) await a.js("location.href='/login'"), await a.sleep(1500);
    if (!(await a.url()).startsWith("/login")) await logout(a);  // still signed in from an earlier step
    await a.tap(card, { css: "button,[role=button],label" });
    await a.field("", email, { css: "input[type=email]" });
    a._lastField = "password";
    await a.field("", password, { css: "input[type=password]" });
    a._lastField = "";
    await a.hideKeyboard();
    await a.tap("Sign in securely", { css: "button" });
    for (let i = 0; i < 30 && (await a.url()).startsWith("/login"); i++) await a.sleep(500);
    await a.sleep(1500);
    a.note(`after ${role} sign-in: ${await a.url()}`);
}
async function logout(a) {
    await a.tap("Sign out of current session", { css: "button" });
    for (let i = 0; i < 20 && !(await a.url()).startsWith("/login"); i++) await a.sleep(500);
    a.note(`after sign-out: ${await a.url()}`);
}
module.exports = { ACCOUNTS, login, logout };

const fs = require("fs");
const path = require("path");
const { login, logout } = require("./common");
// Password reset from the login screen (regression: the login screen had no link to it, DEC-091)
module.exports = async (a) => {
    const { email } = JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../../docs/testing/android/logs/.signup_account"), "utf8"));
    if (!(await a.url()).startsWith("/login")) await logout(a);
    // Password reset
    await a.tap("Forgot password?", { css: "a" });
    await a.sleep(1000);
    a.note(`forgot page: ${await a.url()}`);
    await a.field("", email, { css: "input[type=email]" });
    await a.hideKeyboard();
    await a.shot("01-authentication/13_forgot_password_form");
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(3000);
    a.note(`forgot result text: ${(await a.text()).replace(/\s+/g, " ").slice(-500)}`);
    await a.shot("01-authentication/14_forgot_password_result");
    a.note(`reset link on page: ${await a.js("return [...document.querySelectorAll('a')].map(x=>x.getAttribute('href')).filter(h=>h&&h.includes('reset')).length")}`);
    // Follow the reset link shown in development mode, set a new password, sign in with it
    await a.tap("", { css: "a[href*='reset-password']" });
    await a.sleep(1500);
    a.note(`reset page: ${(await a.url()).split("?")[0]}`);
    a._lastField = "password";
    await a.field("", "AndroidReset#2026", { css: "input[type=password]", index: 0 });
    await a.field("", "AndroidReset#2026", { css: "input[type=password]", index: 1 });
    a._lastField = "";
    await a.hideKeyboard();
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(2500);
    a.note(`reset result: ${(await a.text()).replace(/\s+/g, " ").slice(-300)}`);
    await a.shot("01-authentication/15_password_reset_done");
    await login(a, "patient", [email, "AndroidTest#2026", "Patient"]);
    a.note(`old password refused: ${(await a.url()).startsWith("/login")}`);
    await login(a, "patient", [email, "AndroidReset#2026", "Patient"]);
    a.note(`new password works: ${(await a.url()).startsWith("/patient")}`);
    await a.shot("01-authentication/16_login_with_new_password");
    await logout(a);
};

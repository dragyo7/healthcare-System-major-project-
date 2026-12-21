const { login, logout } = require("./common");
const stamp = Date.now().toString(36);
module.exports = async (a) => {
    const email = `android.pt.${stamp}@example.test`, pw = "AndroidTest#2026";
    if (!(await a.url()).startsWith("/signup")) { await a.tap("Create Account", { css: "button,a" }); }
    await a.tap("Patient", { css: "button,[role=button],label" });
    await a.field("e.g. Priya Sharma", "Android Test Patient", { css: "input" });
    await a.field("priya@example.com", email, { css: "input" });
    a._lastField = "password";
    await a.field("", pw, { css: "input[type=password]", index: 0 });
    await a.field("", pw, { css: "input[type=password]", index: 1 });
    a._lastField = "";
    await a.hideKeyboard();
    await a.tap("", { css: "input[type=checkbox]" });
    await a.shot("01-authentication/10_patient_signup_form_filled");
    await a.tap("Create Patient Account", { css: "button" });
    for (let i = 0; i < 30 && (await a.url()).startsWith("/signup"); i++) await a.sleep(500);
    await a.sleep(1500);
    a.note(`after patient signup: ${await a.url()}`);
    await a.shot("01-authentication/11_patient_signup_result");
    if (!(await a.url()).startsWith("/login") && !(await a.url()).startsWith("/signup")) await logout(a);
    // The new account can sign in
    await login(a, "patient", [email, pw, "Patient"]);
    await a.shot("01-authentication/12_new_patient_first_login");
    await logout(a);
    require("fs").writeFileSync(require("path").resolve(__dirname, "../../../docs/testing/android/logs/.signup_account"), JSON.stringify({ email }));
};

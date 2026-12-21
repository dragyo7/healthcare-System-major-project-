const { login, logout } = require("./common");
const stamp = Date.now().toString(36);
// Receptionist registers a patient without a password (activation link), the patient activates on the device and signs in.
// Screenshots that would show the activation link are taken only after the single-use link has been used.
module.exports = async (a) => {
    const email = `android.reg.${stamp}@example.test`, pw = "AndroidActivate#2026";
    await login(a, "receptionist");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Patient Directory & Reg", { css: "a" });
    await a.waitText("Intake New Patient", 15000);
    // Lookup of an existing patient
    await a.field("Search by patient name, phone, or email...", "Ananya", { css: "input" });
    await a.hideKeyboard();
    await a.sleep(1500);
    a.note(`lookup 'Ananya': ${(await a.js("return [...document.querySelectorAll('tbody tr, li')].map(r=>r.innerText.replace(/\\s+/g,' ')).join(' || ')")).slice(0, 300)}`);
    await a.shot("04-receptionist/01_patient_lookup");
    await a.tap("Intake New Patient", { css: "button" });
    await a.waitText("Patient Intake", 8000);
    await a.field("e.g. Rahul Sharma", "Android Registered Patient", { css: "input" });
    await a.field("e.g. rahul@example.com", email, { css: "input" });
    await a.field("+91 98765 43210", "9000000001", { css: "input" });
    await a.hideKeyboard();
    await a.tap("", { css: "input[type=date]" });
    await a.nativeTap("Set");  // Android's date picker; the default is today
    a.note(`date of birth set to: ${await a.js("return document.querySelector('input[type=date]').value")}`);
    await a.tap("", { css: "textarea[placeholder^='Ask the patient']" }).catch(() => a.tap("", { css: "input[placeholder^='Ask the patient']" }));
    await a.type("Sulfa");
    await a.hideKeyboard();
    await a.shot("04-receptionist/02_registration_form_filled");
    await a.tap("Register Patient Account", { css: "button[type=submit]" });
    await a.sleep(4000);
    const link = await a.js("const i=document.querySelector('input[aria-label=\"Activation link\"]'); return i ? i.value : ''");
    a.note(`registration result: ${(await a.text()).replace(/\s+/g, " ").match(/Patient Registered[^.]*\.?[^.]*\./)?.[0]} | activation link issued: ${!!link}`);
    if (!link) throw new Error("no activation link");
    const path = link.replace(/^https?:\/\/[^/]+/, "");
    await logout(a);
    // The patient opens the emailed link (in-page navigation stands in for tapping it in an email app)
    await a.js(`location.href=${JSON.stringify(path)}; return 1`);
    await a.sleep(2500);
    a.note(`activation page: ${(await a.url()).split("?")[0]}, token prefilled: ${await a.js("const i=document.querySelector(\"input[placeholder='act_sec_...']\"); return !!(i && i.value)")}`);
    a._lastField = "password";
    await a.field("", pw, { css: "input[placeholder='••••••••']", index: 0 });
    await a.field("", pw, { css: "input[placeholder='••••••••']", index: 1 });
    a._lastField = "";
    await a.hideKeyboard();
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(3000);
    a.note(`activation result: ${(await a.text()).replace(/\s+/g, " ").match(/[^.]*(activated|invalid|expired|error)[^.]*[.!]/i)?.[0]}`);
    await a.shot("04-receptionist/03_patient_activation_done");
    // Single-use: the same link again must be refused
    await a.js(`location.href=${JSON.stringify(path)}; return 1`);
    await a.sleep(2500);
    a._lastField = "password";
    await a.field("", pw, { css: "input[placeholder='••••••••']", index: 0 });
    await a.field("", pw, { css: "input[placeholder='••••••••']", index: 1 });
    a._lastField = "";
    await a.hideKeyboard();
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(3000);
    a.note(`reused link: ${(await a.text()).replace(/\s+/g, " ").match(/[^.]*(activated|invalid|expired|already|error)[^.]*[.!]/i)?.[0]}`);
    await a.shot("04-receptionist/04_activation_link_reuse_refused");
    await login(a, "patient", [email, pw, "Patient"]);
    a.note(`activated patient signs in: ${await a.url()} :: ${(await a.text()).replace(/\s+/g, " ").match(/Welcome[^.]{0,40}/)?.[0]}`);
    await a.shot("04-receptionist/05_activated_patient_dashboard");
    await logout(a);
};

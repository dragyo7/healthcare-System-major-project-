const { login, logout } = require("./common");
const PATIENT = ["android.reg.mxxkg0ye@example.test", "AndroidActivate#2026", "Patient"];  // registered and activated in flow 13
const DOCTOR_OPTION = "Dr. Rahul Sharma (Cardiology)";
const pickDay = async (a, css, day, index = 0) => { await a.tap("", { css, index }); await a.nativeTap(String(day)); await a.nativeTap("Set"); };
const fill = async (a, placeholderStart, text) => { await a.tap("", { css: `[placeholder^="${placeholderStart}"]` }); await a.type(text); };
module.exports = async (a) => {
    // A doctor only sees patients they have a care relationship with, so reception first books #119 with Dr. Rahul Sharma
    await login(a, "receptionist");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Appointment Queue", { css: "a" });
    await a.waitText("Schedule New Appointment", 15000);
    await a.tap("Schedule New Appointment", { css: "button" });
    await a.waitText("Confirm Booking", 8000);
    await a.tap("", { css: "form select", index: 0 });
    await a.nativeTap("Android Registered Patient (#119) - 9000000001");
    await a.tap("", { css: "form select", index: 1 });
    await a.nativeTap(DOCTOR_OPTION);
    await pickDay(a, "form input[type=date]", new Date(Date.now() + 864e5).getDate());
    a.note(`booking: ${await a.js("const f=document.querySelector('form'); return JSON.stringify([...f.querySelectorAll('select,input')].map(e=>e.value))")}`);
    await a.tap("Confirm Booking", { css: "button[type=submit]" });
    await a.sleep(3000);
    if (await a.js("return document.body.innerText.includes('already has a consultation scheduled')")) {
        a.note("booking refused: the slot is already taken (double-booking guard); the care relationship exists from the earlier run");
        await a.shot("04-receptionist/11_double_booking_refused");
        await a.tap("Cancel", { css: "form button[type=button]" });
        await a.sleep(800);
    }
    await logout(a);
    await login(a, "doctor");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Discharge Care", { css: "a" });
    await a.sleep(2500);
    await a.tap("", { css: "select", index: 1 });  // index 0 is the header language picker
    await a.nativeTap("Android Registered Patient (ID: #119)");
    await a.sleep(1500);
    await pickDay(a, "input[type=date]", 19, 0);
    await pickDay(a, "input[type=date]", 21, 1);
    await fill(a, "e.g., Essential Hypertension", "Android test admission diagnosis");
    await fill(a, "Patient presented with elevated BP", "Android test summary. Synthetic record.");
    await fill(a, "Maintain low sodium diet", "Android test instructions. Rest for 3 days.");
    await a.hideKeyboard();
    // Regression (DEC-091): leaving the red-flag warning signs empty must be stopped at the field, on screen
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(1500);
    a.note(`submit without warning signs: ${await a.js("const w=document.querySelector('textarea[placeholder^=\"Severe chest\"]'); const r=w.getBoundingClientRect(); return JSON.stringify({valid:w.checkValidity(), message:w.validationMessage, focused: document.activeElement===w, onScreen: r.top>=0 && r.bottom<=innerHeight})")}`);
    await a.shot("03-doctor/04a_discharge_warning_signs_required");
    await fill(a, "Severe chest tightness", "Android test red flags: chest pain, breathlessness");
    await a.hideKeyboard();
    await a.shot("03-doctor/04_discharge_form");
    await a.tap("", { css: "button[type=submit]" });
    await a.sleep(3500);
    a.note(`discharge save: ${(await a.text()).replace(/\s+/g, " ").match(/[^.]*(saved|created|success|persisted|error|failed|required)[^.]*[.!]/i)?.[0]}`);
    await a.shot("03-doctor/05_discharge_saved");
    await logout(a);
    await login(a, "patient", PATIENT);
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Post-Discharge Care", { css: "a" });
    await a.sleep(3000);
    a.note(`patient sees: ${(await a.text()).replace(/\s+/g, " ").match(/Android test[^|]{0,200}/g)?.join(" | ")}`);
    await a.shot("02-patient/11_new_patient_sees_discharge");
    await logout(a);
};

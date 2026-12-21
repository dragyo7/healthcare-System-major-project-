const { login } = require("./common");
// Patient requests an appointment (form defaults: tomorrow 10:00), sees it listed, then cancels it through the native confirm dialog.
module.exports = async (a) => {
    await login(a, "patient");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Appointments & Doctors", { css: "a" });
    await a.waitText("Request Appointment", 15000);
    const before = await a.js("return document.querySelectorAll('button').length && [...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='Cancel').length");
    await a.tap("Request Appointment", { css: "button" });
    await a.waitText("Submit Appointment Request", 8000);
    await a.field("Describe your symptoms or reason for visit...", "Android test booking - follow-up", { css: "textarea" });
    await a.hideKeyboard();
    await a.shot("02-patient/08_booking_form");
    await a.tap("Submit Appointment Request", { css: "button[type=submit]" });
    await a.sleep(3000);
    a.note(`after submit: ${(await a.text()).replace(/\s+/g, " ").match(/[^.]*(success|submitted|request|error|already)[^.]*\./i)?.[0]}`);
    await a.shot("02-patient/09_booking_result");
    await a.waitGone("Submit Appointment Request", 8000).catch(() => {});
    const after = await a.js("return [...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='Cancel').length");
    a.note(`cancellable appointments: before ${before}, after ${after}`);
    await a.tap("Cancel", { css: "button", index: 0 });
    await a.nativeTap("OK");
    await a.sleep(2500);
    const end = await a.js("return [...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='Cancel').length");
    a.note(`cancellable appointments after cancel: ${end}`);
    await a.shot("02-patient/10_after_cancel");
};

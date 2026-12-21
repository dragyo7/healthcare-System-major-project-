const { login } = require("./common");
const REASON = `Android schedule test ${Date.now().toString(36)}`;
const pickDay = async (a, css, day) => {  // opens Android's date picker for the input and picks a day of the shown month
    await a.tap("", { css });
    await a.nativeTap(String(day));
    await a.nativeTap("Set");
};
const rowButtonIndex = (a, title) => a.js(`const rows=[...document.querySelectorAll('tbody tr')].filter(r=>r.querySelector('[title=${JSON.stringify(title)}]')); return rows.findIndex(r=>r.innerText.includes(${JSON.stringify(REASON)}))`);
const rowText = (a) => a.js(`const r=[...document.querySelectorAll('tbody tr')].find(r=>r.innerText.includes(${JSON.stringify(REASON)})); return r ? r.innerText.replace(/\\s+/g,' ') : 'row not found'`);
module.exports = async (a) => {
    const tomorrow = new Date(Date.now() + 864e5).getDate(), dayAfter = new Date(Date.now() + 2 * 864e5).getDate();
    await login(a, "receptionist");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Appointment Queue", { css: "a" });
    await a.waitText("Schedule New Appointment", 15000);
    await a.tap("Schedule New Appointment", { css: "button" });
    await a.waitText("Confirm Booking", 8000);
    await a.tap("", { css: "form select", index: 0 });
    await a.nativeTap("Android Registered Patient (#119) - 9000000001");  // registered in flow 13
    await pickDay(a, "form input[type=date]", tomorrow);
    await a.tap("", { css: "form textarea, form input[placeholder^='e.g. Follow-up']" });
    await a.type(REASON);
    await a.hideKeyboard();
    a.note(`booking form: ${await a.js("const f=document.querySelector('form'); return JSON.stringify([...f.querySelectorAll('select,input,textarea')].map(e=>e.value))")}`);
    await a.shot("04-receptionist/06_schedule_form");
    await a.tap("Confirm Booking", { css: "button[type=submit]" });
    await a.sleep(3000);
    a.note(`after booking: ${await rowText(a)}`);
    await a.shot("04-receptionist/07_scheduled");
    // Reschedule to the day after, 11:00
    await a.tap("", { css: "[title='Reschedule consultation slot']", index: await rowButtonIndex(a, "Reschedule consultation slot") });
    await a.waitText("Reschedule Consultation", 8000);
    await pickDay(a, ".fixed input[type=date]", dayAfter);
    await a.tap("", { css: ".fixed select" });
    await a.nativeTap("11:00 AM");
    await a.shot("04-receptionist/08_reschedule_form");
    await a.tap("", { css: ".fixed button[type=submit]" });
    await a.sleep(3000);
    a.note(`after reschedule: ${await rowText(a)} :: ${(await a.text()).replace(/\s+/g, " ").match(/[^.]*(reschedul|conflict|error)[^.]*\./i)?.[0]}`);
    await a.shot("04-receptionist/09_rescheduled");
    await a.tap("", { css: "[title='Cancel Appointment']", index: await rowButtonIndex(a, "Cancel Appointment") });
    await a.sleep(2500);
    a.note(`after cancel: ${await rowText(a)}`);
    await a.shot("04-receptionist/10_cancelled");
};

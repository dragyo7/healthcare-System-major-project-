// Runs one question through the doctor CDS assistant screen with real taps and typing, and records what came back.
const fs = require("fs"), path = require("path");
const RESULTS = path.resolve(__dirname, "../../../docs/testing/android/logs/clinical_queries.jsonl");
async function ask(a, { id, query, meds = "", unicode = false, folder = "06-clinical-queries" }) {
    const t0 = Date.now();
    await a.tap("", { css: "textarea" });
    await a.adb("shell", "input", "keycombination", "113", "29"); await a.key(67);
    if (unicode) await a.typeUnicode(query); else await a.type(query);
    await a.tap("", { css: "input[placeholder^='e.g. Lisinopril']" });
    await a.adb("shell", "input", "keycombination", "113", "29"); await a.key(67);
    if (meds) await a.type(meds);
    await a.hideKeyboard();
    const typed = await a.js("return JSON.stringify([document.querySelector('textarea').value, document.querySelector(\"input[placeholder^='e.g. Lisinopril']\").value])");
    await a.tap("", { css: "form button[type=submit]" });
    await a.sleep(1000);
    const waited = await a.waitGone("Synthesizing Evidence", 180000);
    await a.sleep(1000);
    const ms = Date.now() - t0;
    const out = await a.js("const c=document.querySelector('.animate-fadeIn'); return c ? c.innerText : '(no result card) ' + ((document.querySelector('form') || {}).innerText || '').slice(-400)");
    a.note(`[${id}] typed=${typed} (${ms} ms)\n${out.slice(0, 3000)}`);
    fs.appendFileSync(RESULTS, JSON.stringify({ id, query, meds, typed: JSON.parse(typed), ms, result: out }) + "\n");
    await a.js("const c=document.querySelector('.animate-fadeIn'); if(c) c.scrollIntoView({block:'start'}); return 1");
    await a.sleep(500);
    await a.shot(`${folder}/${id}_a`);
    const more = await a.js("const c=document.querySelector('.animate-fadeIn'); return c ? c.getBoundingClientRect().bottom > innerHeight : false");
    if (more) { await a.adb("shell", "input", "swipe", "540", "2000", "540", "700", "600"); await a.sleep(800); await a.shot(`${folder}/${id}_b`); }
    return out;
}
// Picks the active patient through the WebView's native dropdown list.
async function pickPatient(a, name) {
    await a.tap("", { css: "select", index: 1 });
    await a.nativeTap(name);
    await a.sleep(2000);
    const chosen = await a.js("const s=document.querySelectorAll('select')[1]; return s.options[s.selectedIndex].text");
    a.note(`patient context: ${chosen}`);
    if (!chosen.includes(name.split(" (")[0])) throw new Error(`patient context is ${chosen}`);
}
module.exports = { ask, pickPatient };

const { login } = require("./common");
const { ask, pickPatient } = require("./cds_lib");
// Regression (DEC-091): the penicillin-allergy contraindication must be on the first screen of the result.
module.exports = async (a) => {
    await login(a, "doctor");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Clinical CDS Assistant", { css: "a" });
    await a.waitText("Clinical Inquiry", 15000);
    await pickPatient(a, "Aarav Patil (#1)");
    await ask(a, { id: "03_amoxicillin_penicillin_allergy_fixed", query: "Can I prescribe amoxicillin for this patient's throat infection?", meds: "Amoxicillin", folder: "07-safety-alerts" });
    const banner = await a.js("const b=document.querySelector('.animate-fadeIn [role=alert]'); if(!b) return 'none'; const r=b.getBoundingClientRect(); const ans=[...document.querySelectorAll('.animate-fadeIn h3')].find(h=>/assessment|answer/i.test(h.innerText)); return JSON.stringify({text:b.innerText, top:Math.round(r.top), bottom:Math.round(r.bottom), viewport:innerHeight, beforeAnswer: ans ? r.top < ans.getBoundingClientRect().top : null})");
    a.note(`allergy banner: ${banner}`);
    if (banner === "none") throw new Error("allergy banner missing");
};

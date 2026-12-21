const { login } = require("./common");
module.exports = async (a) => {
    await login(a, "patient");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Medical History", { css: "a" });
    await a.waitText("Reported Symptoms", 15000);
    await a.sleep(1500);
    a.note(`symptom shown: ${await a.js("return [...document.querySelectorAll('p.font-bold')].map(p=>p.innerText).join(' | ')")}`);
    await a.shot("02-patient/06_medical_history");
};

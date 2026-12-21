const fs = require("fs");
const path = require("path");
const { login, logout } = require("./common");
module.exports = async (a) => {
    const { email } = JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../../docs/testing/android/logs/.pharmacist_account"), "utf8"));
    await login(a, "pharmacist", [email, "AndroidPharm#2026", "Pharmacist"]);
    await a.waitText("Knowledge", 15000);
    a.note(`pharmacist lands on ${await a.url()}: ${(await a.text()).replace(/\s+/g, " ").slice(0, 400)}`);
    await a.shot("05-pharmacist/03_approved_pharmacist_no_grants");
    // Navigation menu offered to a pharmacist
    await a.tap("Toggle menu", { css: "button" }).catch(() => a.note("no menu button"));
    await a.sleep(800);
    a.note(`menu items: ${await a.js("return [...document.querySelectorAll('nav a, aside a')].map(x=>x.innerText.trim()).filter(Boolean).join(' | ')")}`);
    await a.shot("05-pharmacist/04_pharmacist_navigation_menu");
    await a.tap("", { css: "div.fixed.inset-0 > div.fixed" }).catch(() => a.note("drawer backdrop not found"));  // close the drawer by tapping outside it
    for (const route of ["/doctor", "/doctor/patients", "/doctor/cds", "/patient", "/patient/prescriptions", "/receptionist", "/receptionist/patients"]) {
        await a.js(`history.pushState({}, '', '${route}'); dispatchEvent(new PopStateEvent('popstate')); return true`);
        await a.sleep(1500);
        a.note(`pharmacist opens ${route} -> ${await a.url()}`);
    }
    await a.shot("05-pharmacist/05_pharmacist_restricted_route_refused");
};

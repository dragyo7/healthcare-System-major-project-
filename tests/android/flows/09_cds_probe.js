const { login } = require("./common");
const { ask } = require("./cds_lib");
module.exports = async (a) => {
    await login(a, "doctor");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Clinical CDS Assistant", { css: "a" });
    await a.waitText("Clinical Inquiry", 15000);
    a.note(`patient context: ${await a.js("const s=document.querySelector('select'); return s.options[s.selectedIndex].text")}`);
    await ask(a, { id: "probe_amlodipine", query: "What are the side effects of amlodipine?" });
};

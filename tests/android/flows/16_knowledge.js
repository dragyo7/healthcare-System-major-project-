const fs = require("fs"), path = require("path");
const { login, logout } = require("./common");
const { ask, pickPatient } = require("./cds_lib");
const PHARM = [JSON.parse(fs.readFileSync(path.resolve(__dirname, "../../../docs/testing/android/logs/.pharmacist_account"), "utf8")).email, "AndroidPharm#2026", "Pharmacist"];
const F = "08-knowledge-management";
const say = async (a, re) => (await a.text()).replace(/\s+/g, " ").match(re)?.[0];
const openKnowledge = async (a, tab) => {
    if (!(await a.url()).startsWith("/knowledge")) { await a.tap("Toggle menu", { css: "button" }); await a.tap("Knowledge Base", { css: "a" }); }
    await a.waitText("Your permissions", 15000);
    await a.tap(tab, { css: "[role=tab]" });
    await a.sleep(1500);
};
const openProposal = async (a, text) => { await a.tap(text, { css: "tbody tr, tr" }); await a.sleep(1500); };
const askDoctor = async (a, id) => {
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Clinical CDS Assistant", { css: "a" });
    await a.waitText("Clinical Inquiry", 15000);
    await pickPatient(a, "Ananya Deshmukh (#2)");
    return ask(a, { id, query: "What are the side effects of Stamlo?", folder: F });
};
module.exports = async (a) => {
    // 0. Before: the brand name is unknown
    await login(a, "doctor");
    const before = await askDoctor(a, "01_stamlo_before_publish");
    a.note(`BEFORE: ${before.replace(/\s+/g, " ").slice(0, 300)}`);
    // 1. Contributor drafts and submits
    await openKnowledge(a, "Proposals");
    a.note(`doctor permissions: ${await say(a, /Your permissions:[^\n]{0,80}/)}`);
    await a.tap("", { css: "select[aria-label='Proposal type']" });
    await a.nativeTap("Other names of a medicine - reviewed by a pharmacist");
    await a.field("Medicine in the corpus, e.g. Acetaminophen", "Amlodipine", { css: "input" });
    await a.field("Other names, separated by ; e.g. Crocin; Dolo", "Stamlo; Amlong", { css: "input" });
    await a.hideKeyboard();
    await a.tap("Create draft", { css: "button[type=submit]" });
    await a.sleep(2500);
    a.note(`after create: ${await say(a, /[^.]*(draft|created|error|invalid)[^.]*\./i)}`);
    await openProposal(a, "Amlodipine");
    await a.shot(`${F}/02_doctor_draft`);
    await a.tap("Submit for review", { css: "button" });
    await a.sleep(2500);
    a.note(`after submit: ${await say(a, /Submitted for review\.|[^.]*error[^.]*\./i)}`);
    await a.shot(`${F}/03_doctor_submitted`);
    await logout(a);
    // 2. Pharmacist reviews and approves; holding publish too, they still may not publish their own approval
    await login(a, "pharmacist", PHARM);
    await openKnowledge(a, "Proposals");
    a.note(`pharmacist permissions: ${await say(a, /Your permissions:[^\n]{0,100}/)}`);
    await openProposal(a, "Amlodipine");
    await a.field("What you checked: accuracy, evidence, dates, licence", "Android test: both names are amlodipine brands in India", { css: "textarea" });
    await a.hideKeyboard();
    await a.shot(`${F}/04_pharmacist_review`);
    await a.tap("Approve", { css: "button" });
    await a.sleep(2500);
    a.note(`after approve: ${await say(a, /Approved\.[^.]*\.|[^.]*error[^.]*\./i)}`);
    await openProposal(a, "Amlodipine").catch(() => {});
    a.note(`reviewer-publisher sees: ${await say(a, /You approved this proposal[^.]*\./)} | publish button: ${await a.js("return [...document.querySelectorAll('button')].some(b=>/^Publish/.test(b.innerText.trim()))")}`);
    await a.shot(`${F}/05_reviewer_cannot_publish`);
    await logout(a);
    // 3. Independent publisher publishes
    await login(a, "receptionist");
    await openKnowledge(a, "Proposals");
    a.note(`receptionist permissions: ${await say(a, /Your permissions:[^\n]{0,100}/)}`);
    await openProposal(a, "Amlodipine");
    await a.tap("Publish", { css: "button" });
    await a.waitGone("Publishing", 120000);
    await a.sleep(1500);
    a.note(`after publish: ${await say(a, /Published as version[^.]*\.|[^.]*(error|refused|failed)[^.]*\./i)}`);
    await a.shot(`${F}/06_published`);
    await logout(a);
    // 4. After: the assistant resolves the new name
    await login(a, "doctor");
    const after = await askDoctor(a, "07_stamlo_after_publish");
    a.note(`AFTER: ${after.replace(/\s+/g, " ").slice(0, 300)}`);
    await logout(a);
    // 5. Emergency rollback, then the removed version must not come back without a new review
    await login(a, "receptionist");
    await openKnowledge(a, "Versions");
    a.note(`versions: ${(await a.js("return [...document.querySelectorAll('tbody tr')].map(r=>r.innerText.replace(/\\s+/g,' ')).join(' || ')")).slice(0, 500)}`);
    await a.shot(`${F}/08_versions`);
    await a.tap("Restore", { css: "button", index: 0 });
    await a.sleep(800);
    await a.field("Reason (recorded in the audit log)", "Android test emergency: remove the brand aliases pending recheck", { css: "textarea" });
    await a.hideKeyboard();
    await a.tap("Emergency correction", { css: "label" });
    await a.shot(`${F}/09_emergency_rollback_form`);
    await a.tap("Restore", { css: "button", index: (await a.js("return [...document.querySelectorAll('button')].filter(b=>b.innerText.trim()==='Restore').length")) - 1 });
    await a.waitGone("Restoring", 120000).catch(() => {});
    await a.sleep(2500);
    a.note(`after emergency rollback: ${await say(a, /[^.]*(Restored|version|refused|error)[^.]*\./i)}`);
    a.note(`versions now: ${(await a.js("return [...document.querySelectorAll('tbody tr')].map(r=>r.innerText.replace(/\\s+/g,' ')).join(' || ')")).slice(0, 600)}`);
    await a.shot(`${F}/10_after_emergency_rollback`);
    await logout(a);
    await login(a, "doctor");
    const rolled = await askDoctor(a, "11_stamlo_after_rollback");
    a.note(`AFTER ROLLBACK: ${rolled.replace(/\s+/g, " ").slice(0, 300)}`);
    await logout(a);
};

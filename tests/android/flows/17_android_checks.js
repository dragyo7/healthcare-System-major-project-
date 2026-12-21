const { spawnSync } = require("child_process");
const { login, logout } = require("./common");
const ADB = "D:/Android Stuudio SDK/Sdk/platform-tools/adb";
const sh = (...args) => spawnSync(ADB, ["shell", ...args], { encoding: "utf8" }).stdout;
const F = "09-errors-and-regressions";
module.exports = async (a) => {
    // Back button inside the app: drawer navigation, then Back returns to the previous screen
    await login(a, "doctor");
    // Start from a fresh launch with the saved session, as a user reopening the app does (the sign-in
    // helper above loads /login as a new page, which a user never does)
    sh("am", "force-stop", "com.abhyudaya.medai");
    sh("am", "start", "-W", "-n", "com.abhyudaya.medai/.MainActivity");
    await a.reconnect();
    await a.sleep(2500);
    a.note(`fresh launch: ${await a.url()}, history length ${await a.js("return history.length")}`);
    a.note(`dashboard text: ${(await a.text()).replace(/\s+/g, " ").slice(0, 200)}`);
    await a.shot("03-doctor/06_dashboard");
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Patients Dossier", { css: "a" });
    await a.sleep(2000);
    const before = await a.url();
    await a.shot("03-doctor/07_patient_list");
    await a.back();
    await a.sleep(1500);
    const afterBack = await a.url();
    a.note(`back: ${before} -> ${afterBack}`);
    if (afterBack !== "/doctor") throw new Error(`Back from ${before} should return to /doctor, got ${afterBack}`);
    // Back on the first screen leaves the app (not the sign-in form); relaunching keeps the session
    await a.back();
    await a.sleep(1500);
    const top = sh("dumpsys", "activity", "activities").match(/topResumedActivity=\S+ \S+ (\S+)/)?.[1];
    a.note(`back from dashboard: top activity ${top}`);
    if (/medai/.test(top || "")) throw new Error(`Back from the dashboard stayed in the app at ${await a.url()}`);
    sh("am", "start", "-W", "-n", "com.abhyudaya.medai/.MainActivity");
    await a.reconnect();
    await a.sleep(2000);
    a.note(`relaunch: ${await a.url()}`);
    // Network interruption: switch off the device's networks, try a screen that calls the API, then restore
    await a.tap("Toggle menu", { css: "button" });
    sh("svc", "wifi", "disable"); sh("svc", "data", "disable");
    await a.sleep(3000);
    await a.tap("Clinical CDS Assistant", { css: "a" });
    await a.sleep(8000);
    const offline = (await a.text()).replace(/\s+/g, " ");
    a.note(`offline: url=${await a.url()} message=${offline.match(/[^.]*(network|offline|connect|reach|failed|unavailable|error)[^.]*[.!]?/i)?.[0]}`);
    if (!offline.includes("Could not load your patient list")) throw new Error("offline CDS screen does not say the patient list failed to load");
    await a.tap("Could not load your patient list", { css: "*" }).catch(() => {});  // bring the message into view
    await a.shot(`${F}/17_network_off`);
    sh("svc", "wifi", "enable"); sh("svc", "data", "enable");
    await a.sleep(8000);
    await a.tap("Toggle menu", { css: "button" });
    await a.tap("Dashboard", { css: "a" });
    await a.sleep(4000);
    a.note(`network restored: url=${await a.url()} text=${(await a.text()).replace(/\s+/g, " ").slice(0, 150)}`);
    await a.shot(`${F}/18_network_restored`);
    await logout(a);
};

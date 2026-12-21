// Opens every menu item of a role through the navigation drawer, screenshots it and records what loaded.
const { login } = require("./common");
const fs = require("fs"), path = require("path");
module.exports = (role, folder, items) => async (a) => {
    await login(a, role);
    const results = [];
    for (const [i, label] of items.entries()) {
        await a.tap("Toggle menu", { css: "button" });
        await a.tap(label, { css: "nav a, aside a, a" });
        await a.sleep(2500);
        const busy = await a.waitGone("Loading", 20000);
        const info = await a.js(`const t = document.body.innerText; return JSON.stringify({ url: location.pathname, chars: t.length,
            errors: (t.match(/[^\\n]*(error|failed|unable|unavailable|something went wrong)[^\\n]*/gi) || []).slice(0, 3),
            heading: (document.querySelector('main h1, main h2, h1, h2') || {}).innerText })`);
        results.push({ label, loadWaitMs: busy, ...JSON.parse(info) });
        a.note(`${label}: ${info}`);
        await a.shot(`${folder}/${String(i + 1).padStart(2, "0")}_${label.replace(/[^A-Za-z]+/g, "_").toLowerCase()}`);
    }
    fs.writeFileSync(path.resolve(__dirname, `../../../docs/testing/android/logs/tour_${role}.json`), JSON.stringify(results, null, 1));
};

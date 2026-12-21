// Drives the CDSS Healthcare Android app on an emulator through real input events.
//   node tests/android/ui_driver.js <steps.js> [log-name]
// Taps and keys go through `adb shell input` (the same path as a finger and keyboard). The WebView DevTools
// socket is used only to locate elements on screen and read page state; it never clicks. Screenshots are taken
// with `adb exec-out screencap` and saved unedited. Hindi/Marathi text cannot be typed with `adb input text`
// (ASCII only), so `typeUnicode` commits it through DevTools Input.insertText, the same event an IME sends.
// Needs: emulator running, app launched, `adb forward tcp:9333 localabstract:webview_devtools_remote_<pid>`.
const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const ADB = process.env.ADB || "D:/Android Stuudio SDK/Sdk/platform-tools/adb.exe";
const OUT = path.resolve(__dirname, "../../docs/testing/android");
const PKG = "com.abhyudaya.medai";
const adb = (...args) => spawnSync(ADB, args, { encoding: "utf8" }).stdout;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = [];
const note = (s) => { const line = `[${new Date().toISOString().slice(11, 19)}] ${s}`; log.push(line); console.log(line); };

let ws, id = 0;
const pending = {}, consoleLines = [];
async function connect() {
    const pid = adb("shell", "pidof", PKG).trim();
    if (!pid) throw new Error("app is not running");
    spawnSync(ADB, ["forward", "tcp:9333", `localabstract:webview_devtools_remote_${pid}`]);
    for (let i = 0; i < 20; i++) {
        try {
            const pages = await (await fetch("http://127.0.0.1:9333/json")).json();
            const page = pages.find((p) => p.type === "page");
            if (page) {
                ws = new WebSocket(page.webSocketDebuggerUrl);
                break;
            }
        } catch (_) { /* WebView not ready yet */ }
        await sleep(500);
    }
    ws.onmessage = (e) => {
        const m = JSON.parse(e.data);
        if (m.id && pending[m.id]) { pending[m.id](m); delete pending[m.id]; }
        if (m.method === "Runtime.consoleAPICalled") consoleLines.push(`${m.params.type}: ${m.params.args.map((a) => a.value ?? a.description).join(" ").slice(0, 300)}`);
        if (m.method === "Runtime.exceptionThrown") consoleLines.push(`EXCEPTION: ${m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text}`);
        if (m.method === "Log.entryAdded") consoleLines.push(`${m.params.entry.level}: ${m.params.entry.text.slice(0, 300)}`);
    };
    await new Promise((r) => (ws.onopen = r));
    await send("Runtime.enable");
    await send("Log.enable");
}
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
async function js(expr) {
    const res = await send("Runtime.evaluate", { expression: `(async()=>{${expr}})()`, awaitPromise: true, returnByValue: true, timeout: 90000 });
    if (res.result.exceptionDetails) throw new Error(res.result.exceptionDetails.exception?.description || "page error");
    return res.result.result.value;
}

// Where the WebView sits on the screen, from the accessibility tree (status bar, edge-to-edge insets).
let origin = null;
function webviewOrigin() {
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml");
    const xml = adb("shell", "cat", "/sdcard/ui.xml");
    const m = xml.match(/class="android\.webkit\.WebView"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/);
    if (!m) throw new Error("WebView not found in the window hierarchy");
    origin = { x: +m[1], y: +m[2] };
    return origin;
}

const FIND = `
const want = Q.text.toLowerCase(), sel = Q.css || 'button,a,[role=button],[role=tab],input,textarea,select,label,summary,li,span,p,div,h1,h2,h3';
const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
const label = (el) => ((el.getAttribute('aria-label') || el.getAttribute('title') || '') + ' ' + (el.placeholder || '') + ' ' + (el.innerText || el.value || '')).trim().toLowerCase().replace(/\\s+/g, ' ');
let all = [...document.querySelectorAll(sel)].filter(vis);
if (Q.text) {
  const exact = all.filter((el) => label(el) === want || (el.innerText || '').trim().toLowerCase() === want || (el.placeholder || '').toLowerCase() === want || (el.getAttribute('aria-label') || el.getAttribute('title') || '').toLowerCase() === want);
  all = exact.length ? exact : all.filter((el) => label(el).includes(want));
  all.sort((a, b) => label(a).length - label(b).length);
}
const el = all[Q.index || 0];
if (!el) return null;
el.scrollIntoView({ block: 'center', inline: 'nearest' });
await new Promise((r) => setTimeout(r, 350));
const r = el.getBoundingClientRect(), vv = window.visualViewport;
const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
if (top && top !== el && !el.contains(top) && !top.contains(el)) return { covered: (top.tagName + ' ' + (top.innerText || '').slice(0, 40)) };
return { x: r.left + r.width / 2 - (vv ? vv.offsetLeft : 0), y: r.top + r.height / 2 - (vv ? vv.offsetTop : 0), dpr: devicePixelRatio, tag: el.tagName, text: label(el).slice(0, 60) };`;

const api = {
    js, sleep, note, adb,
    // Taps a native Android view (e.g. the OK button of a window.confirm dialog) found by its text.
    async nativeTap(text) {
        for (let i = 0; i < 10; i++) {
            adb("shell", "uiautomator", "dump", "/sdcard/ui.xml");
            const xml = adb("shell", "cat", "/sdcard/ui.xml");
            const m = xml.match(new RegExp(`text="${text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}"[^>]*bounds="\\[(\\d+),(\\d+)\\]\\[(\\d+),(\\d+)\\]"`, "i"));
            if (m) {
                const x = (+m[1] + +m[3]) >> 1, y = (+m[2] + +m[4]) >> 1;
                adb("shell", "input", "tap", String(x), String(y));
                note(`native tap "${text}" at ${x},${y}`);
                await sleep(800);
                return;
            }
            await sleep(500);
        }
        throw new Error(`native view not on screen: "${text}"`);
    },
    async find(text, opts = {}) { return js(`const Q=${JSON.stringify({ text, ...opts })};${FIND}`); },
    async tap(text, opts = {}) {
        let hit = null;
        for (let i = 0; i < (opts.tries || 20) && !(hit && !hit.covered); i++) { hit = await api.find(text, opts); if (!hit || hit.covered) await sleep(500); }
        if (!hit) throw new Error(`not on screen: "${text}"`);
        if (hit.covered) throw new Error(`"${text}" is covered by ${hit.covered}`);
        webviewOrigin();  // re-read every tap: the window can move (keyboard, relaunch)
        const x = Math.round(origin.x + hit.x * hit.dpr), y = Math.round(origin.y + hit.y * hit.dpr);
        adb("shell", "input", "tap", String(x), String(y));
        note(`tap "${text}" -> ${hit.tag} "${hit.text}" at ${x},${y}`);
        await sleep(opts.after ?? 700);
    },
    async type(text) {  // ASCII through the device keyboard path
        const esc = text.replace(/([\\'"&<>()|;*$`!?#~{}[\]])/g, "\\$1").replace(/ /g, "%s");
        adb("shell", "input", "text", esc);
        note(`type "${/pass/i.test(api._lastField || "") ? "********" : text}"`);
        await sleep(400);
    },
    async typeUnicode(text) { await send("Input.insertText", { text }); note(`ime-commit "${text}"`); await sleep(400); },
    async field(label, text, opts = {}) {  // tap a field, clear it, type
        api._lastField = label;
        await api.tap(label, { css: "input,textarea,select", ...opts });
        adb("shell", "input", "keycombination", "113", "29");  // Ctrl+A
        adb("shell", "input", "keyevent", "67");               // Delete
        if (opts.unicode) await api.typeUnicode(text); else await api.type(text);
    },
    key(code) { adb("shell", "input", "keyevent", String(code)); note(`key ${code}`); return sleep(800); },
    back() { return api.key(4); },
    // Closes the soft keyboard the way a phone user does: Back, and only while the keyboard is up (Back with the
    // keyboard up closes only the keyboard). Escape was used before but it also closes the app's modals.
    async hideKeyboard() {
        if (/mInputShown=true/.test(adb("shell", "dumpsys", "input_method"))) { await api.key(4); await sleep(400); }
    },
    async waitText(text, ms = 60000) {
        const t0 = Date.now();
        while (Date.now() - t0 < ms) {
            if (await js(`return document.body.innerText.toLowerCase().includes(${JSON.stringify(text.toLowerCase())})`)) { note(`saw "${text}" after ${Date.now() - t0} ms`); return true; }
            await sleep(500);
        }
        note(`TIMEOUT waiting for "${text}"`);
        return false;
    },
    async waitGone(text, ms = 120000) {
        const t0 = Date.now();
        while (Date.now() - t0 < ms) {
            if (!(await js(`return document.body.innerText.toLowerCase().includes(${JSON.stringify(text.toLowerCase())})`))) return Date.now() - t0;
            await sleep(500);
        }
        return -1;
    },
    text() { return js("return document.body.innerText"); },
    url() { return js("return location.pathname + location.search"); },
    async shot(rel) {
        const file = path.join(OUT, rel.endsWith(".png") ? rel : `${rel}.png`);
        fs.mkdirSync(path.dirname(file), { recursive: true });
        const png = spawnSync(ADB, ["exec-out", "screencap", "-p"], { maxBuffer: 64 << 20 }).stdout;
        fs.writeFileSync(file, png);
        note(`screenshot ${path.relative(OUT, file)}`);
    },
    async reconnect() { try { ws.close(); } catch (_) {} origin = null; await sleep(1500); await connect(); },
};

(async () => {
    const steps = require(path.resolve(process.argv[2]));
    const name = process.argv[3] || path.basename(process.argv[2], ".js");
    await connect();
    let ok = true;
    try { await steps(api); } catch (e) { ok = false; note(`STEP FAILED: ${e.message}`); try { await api.shot(`09-errors-and-regressions/${name}_failure`); } catch (_) {} }
    fs.mkdirSync(path.join(OUT, "logs"), { recursive: true });
    fs.writeFileSync(path.join(OUT, "logs", `${name}.log`), log.join("\n") + "\n\nWEBVIEW CONSOLE:\n" + consoleLines.join("\n") + "\n");
    try { ws.close(); } catch (_) {}
    process.exit(ok ? 0 : 1);
})();

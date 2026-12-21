const { login } = require("./common");
module.exports = async (a) => {
    if (await a.js("return document.documentElement.classList.contains('dark')")) await a.tap("", { css: "button[aria-label*='theme' i],button[title*='theme' i]" });
    await login(a, "doctor");
    a.adb("shell", "am", "force-stop", "com.abhyudaya.medai");   // killed right after sign-in
    a.note("force-stopped immediately after sign-in");
};

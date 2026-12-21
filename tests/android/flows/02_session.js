const { login } = require("./common");
const KEYS = "return JSON.stringify({ls: Object.keys(localStorage), ss: Object.keys(sessionStorage)})";
module.exports = async (a) => {
    await login(a, "patient", ["nobody.unknown@example.test", "not-a-real-pass", "Patient"]);
    await a.sleep(1500);
    await a.shot("01-authentication/02_invalid_credentials_error");
    await login(a, "patient");
    a.note(`storage after login: ${await a.js(KEYS)}`);
    // Background and return
    a.adb("shell", "input", "keyevent", "3"); await a.sleep(3000);
    a.adb("shell", "am", "start", "-n", "com.abhyudaya.medai/.MainActivity"); await a.sleep(3000);
    a.note(`after background/resume: ${await a.url()}`);
    await a.shot("01-authentication/05_session_after_background_resume");
};

// Android may clear WebView localStorage (Capacitor storage guide); DEC-088 saw sign-outs after a kill.
// Sign in, wipe the WebView's Local Storage on disk as Android would, relaunch: the session must come back
// from native Preferences (DEC-094). A control run wipes the native copy too and must land on sign-in.
const { spawnSync } = require("child_process");
const { login, logout } = require("./common");
const ADB = "D:/Android Stuudio SDK/Sdk/platform-tools/adb";
const PKG = "com.abhyudaya.medai";
const sh = (...args) => spawnSync(ADB, ["shell", ...args], { encoding: "utf8" }).stdout;
const prefKeys = () => (sh("run-as", PKG, "cat", "shared_prefs/CapacitorStorage.xml").match(/name="[^"]+"/g) || []).join(" ");

async function wipeAndRelaunch(a, alsoNative) {
    sh("am", "force-stop", PKG);
    sh("run-as", PKG, "rm", "-rf", "'app_webview/Default/Local Storage'");  // adb joins args into one shell line: quote the space
    if (alsoNative) sh("run-as", PKG, "rm", "-f", "shared_prefs/CapacitorStorage.xml");
    if (/Local Storage/.test(sh("run-as", PKG, "ls", "app_webview/Default"))) throw new Error("Local Storage was not wiped");
    sh("am", "start", "-W", "-n", `${PKG}/.MainActivity`);
    await a.reconnect();
    await a.sleep(3000);
    return a.url();
}

module.exports = async (a) => {
    // Control: both copies wiped -> signed out. Proves the wipe removes the WebView's session.
    await login(a, "doctor");
    await a.sleep(1500);
    const control = await wipeAndRelaunch(a, true);
    a.note(`control, WebView and native copies wiped: ${control}`);
    if (!control.startsWith("/login")) throw new Error(`control: expected /login, got ${control}`);

    // Fix: only the WebView copy wiped -> the session comes back from native Preferences
    await login(a, "doctor");
    await a.sleep(1500);
    a.note(`native Preferences keys after sign-in: ${prefKeys()}`);
    if (!/cdss_token/.test(prefKeys())) throw new Error("session not saved to native Preferences");
    const url = await wipeAndRelaunch(a, false);
    a.note(`WebView copy wiped, native kept: ${url}`);
    await a.shot("01-authentication/10_session_restored_after_storage_wipe");
    if (!url.startsWith("/doctor")) throw new Error(`expected the doctor dashboard, got ${url}`);

    // Sign-out must remove the native copy too, or a wiped device would sign the user back in
    await logout(a);
    await a.sleep(1000);
    a.note(`native Preferences after sign-out: ${prefKeys() || "(none)"}`);
    if (/cdss_token/.test(prefKeys())) throw new Error("sign-out left the token in native Preferences");
};

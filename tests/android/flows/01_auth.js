const { login, logout } = require("./common");
module.exports = async (a) => {
    // Invalid credentials
    await login(a, "doctor", ["doctor@gmail.com", "wrong-password-1", "Doctor"]);
    await a.sleep(1500);
    a.note(`invalid login message present: ${/invalid|incorrect|failed/i.test(await a.text())}`);
    await a.shot("01-authentication/02_invalid_credentials_error");
    for (const role of ["doctor", "receptionist", "patient"]) {
        await login(a, role);
        await a.shot(`01-authentication/03_${role}_dashboard_after_login`);
        await logout(a);
    }
    await a.shot("01-authentication/04_after_logout_login_screen");
};

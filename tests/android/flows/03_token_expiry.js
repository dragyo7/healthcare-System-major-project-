// Expired and tampered sessions. The expired token is signed with the TEST backend's fallback key
// (scripts/start_test_backend.js), read at run time and never printed.
const fs = require("fs");
const path = require("path");
const jwt = require(path.resolve(__dirname, "../../../Portal Major P/Bhumi/Doctor portal/backend/node_modules/jsonwebtoken"));
const { login } = require("./common");
const KEY = fs.readFileSync(path.resolve(__dirname, "../../../scripts/start_test_backend.js"), "utf8").match(/JWT_SECRET\s*\|\|\s*"([^"]+)"/)[1];
const tokenKeys = "Object.keys(localStorage).filter(k => /token|^doctor$|^patient$/.test(k))";
async function replaceToken(a, value) {
    await a.js(`for (const k of ${tokenKeys}) { const v = localStorage.getItem(k); if (v && v.split('.').length === 3) localStorage.setItem(k, ${JSON.stringify(value)}); } return true`);
}
module.exports = async (a) => {
    // 1. Expired token (signed correctly, exp in the past)
    const current = await a.js(`return localStorage.getItem('cdss_token') || localStorage.getItem('token')`);
    const payload = JSON.parse(Buffer.from(current.split(".")[1], "base64url").toString());
    delete payload.iat; delete payload.exp;
    const expired = jwt.sign({ ...payload, exp: Math.floor(Date.now() / 1000) - 60 }, KEY);
    await replaceToken(a, expired);
    a.note(`doctor token replaced by an expired one (role ${payload.role})`);
    await a.tap("Patients", { css: "a,button" }).catch(async () => { await a.tap("Toggle menu", { css: "button" }); await a.tap("Patients", { css: "a,button" }); });
    for (let i = 0; i < 20 && !(await a.url()).startsWith("/login"); i++) await a.sleep(500);
    a.note(`after using an expired token: ${await a.url()}; tokens left: ${await a.js(`return JSON.stringify(${tokenKeys})`)}`);
    await a.shot("01-authentication/08_expired_token_returns_to_login");
    // 2. Tampered token
    await login(a, "patient");
    await replaceToken(a, "eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoicGF0aWVudCJ9.tampered-signature");
    await a.tap("Prescriptions", { css: "a,button" }).catch(async () => { await a.tap("Toggle menu", { css: "button" }); await a.tap("Prescriptions", { css: "a,button" }); });
    for (let i = 0; i < 20 && !(await a.url()).startsWith("/login"); i++) await a.sleep(500);
    a.note(`after using a tampered token: ${await a.url()}`);
    await a.shot("01-authentication/09_invalid_token_returns_to_login");
};

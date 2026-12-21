const mysql = require("mysql2");
const path = require("path");

require("dotenv").config();

if (process.env.NODE_ENV === "test") {
    try {
        const guardPath = path.resolve(__dirname, "../../../../../../tests/safety/databaseSafetyGuard");
        const { verifyTestDatabasePreflight } = require(guardPath);
        verifyTestDatabasePreflight(process.env.DB_NAME);
    } catch (err) {
        if (err.message && err.message.startsWith("SAFETY")) {
            throw err;
        }
    }
}

const db = mysql.createPool({
    host: process.env.DB_HOST,
    port: Number(process.env.DB_PORT) || 3306,
    user: process.env.DB_USER,
    password: process.env.DB_PASSWORD,
    database: process.env.DB_NAME,
    // DATE columns (appointment, birth, discharge dates) stay "YYYY-MM-DD". As Date objects they became local
    // midnight, sent as the previous day in UTC ("2026-12-22" -> "2026-12-21T18:30:00Z" in India).
    dateStrings: ["DATE"],
    // mysql2 >= 3.26 fetches MySQL's RSA key only on opt-in; safe over loopback (no network path), remote needs TLS
    allowPublicKeyRetrieval: ["localhost", "127.0.0.1", "::1"].includes(process.env.DB_HOST || "localhost")
});

module.exports = db.promise();
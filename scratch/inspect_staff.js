const fs = require("fs");
const path = require("path");
const mysql = require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise"));
const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, "test_db_config.json"), "utf8"));

(async () => {
    const conn = await mysql.createConnection({
        host: cfg.host,
        port: cfg.port,
        user: cfg.user,
        password: cfg.password,
        database: cfg.database
    });
    const [docs] = await conn.execute("SELECT u.user_id, u.email, u.role, d.doctor_id FROM users u JOIN doctors d ON u.user_id = d.user_id");
    console.log("Doctors count:", docs.length, docs);
    const [recs] = await conn.execute("SELECT user_id, email, role FROM users WHERE role = 'receptionist'");
    console.log("Receptionists count:", recs.length, recs);
    await conn.end();
})();

const path = require('path');
const mysql = require(path.resolve(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise'));
require(path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/node_modules/dotenv")).config({
    path: path.join(__dirname, "../Portal Major P/Bhumi/Doctor portal/backend/.env")
});

async function main() {
    const conn = await mysql.createConnection({
        host: process.env.DB_HOST || '127.0.0.1',
        user: process.env.DB_USER || 'root',
        password: process.env.DB_PASSWORD || '',
        port: Number(process.env.DB_PORT) || 3306
    });

    try {
        const [primaryCols] = await conn.execute("SHOW COLUMNS FROM rag_healthcare.users");
        const pConsent = primaryCols.map(c => c.Field).filter(f => f.includes('consent'));
        console.log("rag_healthcare.users consent columns:", pConsent);

        const [testCols] = await conn.execute("SHOW COLUMNS FROM rag_healthcare_test.users");
        const tConsent = testCols.map(c => c.Field).filter(f => f.includes('consent'));
        console.log("rag_healthcare_test.users consent columns:", tConsent);
    } finally {
        await conn.end();
    }
}

main().catch(err => {
    console.error("Error:", err);
    process.exit(1);
});

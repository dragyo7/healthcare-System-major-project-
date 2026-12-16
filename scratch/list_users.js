const mysql = require('./Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise');

async function main() {
  const conn = await mysql.createConnection({
    host: 'localhost',
    user: 'root',
    password: 'bhumi',
    database: 'rag_healthcare_test'
  });
  const [rows] = await conn.execute("SELECT user_id, email, role, full_name FROM users LIMIT 15");
  console.log("USERS IN rag_healthcare_test:", rows);
  await conn.end();
}
main().catch(console.error);

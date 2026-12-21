const path = require('path');
require(path.join(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/node_modules/dotenv')).config({
    path: path.join(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/.env')
});
const mysql = require(path.join(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend/node_modules/mysql2/promise'));

async function verify() {
  const conn = await mysql.createConnection({
    host: process.env.DB_HOST || '127.0.0.1',
    user: process.env.DB_USER || 'root',
    password: process.env.DB_PASSWORD,
    port: Number(process.env.DB_PORT) || 3306
  });

  // Check rag_healthcare
  const [primaryCols] = await conn.query("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='rag_healthcare' AND TABLE_NAME='users' AND COLUMN_NAME='single_receptionist'");
  const [primaryIndexes] = await conn.query("SELECT INDEX_NAME FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA='rag_healthcare' AND TABLE_NAME='users' AND INDEX_NAME='uq_single_receptionist'");
  const [primaryUsers] = await conn.query("SELECT COUNT(user_id) as c FROM rag_healthcare.users");
  const [primaryDoctors] = await conn.query("SELECT COUNT(doctor_id) as c FROM rag_healthcare.doctors");

  console.log("PRIMARY DB (rag_healthcare):");
  console.log("  single_receptionist column exists:", primaryCols.length > 0);
  console.log("  uq_single_receptionist index exists:", primaryIndexes.length > 0);
  console.log("  users count:", primaryUsers[0].c, "(must be exactly 176)");
  console.log("  doctors count:", primaryDoctors[0].c, "(must be exactly 15)");

  // Check rag_healthcare_test
  const [testCols] = await conn.query("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='rag_healthcare_test' AND TABLE_NAME='users' AND COLUMN_NAME='single_receptionist'");
  const [testIndexes] = await conn.query("SELECT INDEX_NAME FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA='rag_healthcare_test' AND TABLE_NAME='users' AND INDEX_NAME='uq_single_receptionist'");
  console.log("TEST DB (rag_healthcare_test):");
  console.log("  single_receptionist column exists:", testCols.length > 0);
  console.log("  uq_single_receptionist index exists:", testIndexes.length > 0);

  // Check how duplicate receptionist signup is prevented
  const [emailIndex] = await conn.query("SELECT INDEX_NAME FROM INFORMATION_SCHEMA.STATISTICS WHERE TABLE_SCHEMA='rag_healthcare' AND TABLE_NAME='users' AND COLUMN_NAME='email'");
  console.log("  Email indexes in users table:", emailIndex.map(i => i.INDEX_NAME));

  await conn.end();
}

verify().catch(console.error);

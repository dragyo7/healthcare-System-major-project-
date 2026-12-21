/**
 * scratch/audit_doctor_data.js
 */
const path = require('path');
const backendDir = path.join(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend');
const mysql = require(path.join(backendDir, 'node_modules/mysql2/promise'));
require(path.join(backendDir, 'node_modules/dotenv')).config({ path: path.join(backendDir, '.env') });

async function audit() {
  const conn = await mysql.createConnection({
    host: process.env.DB_HOST || 'localhost',
    user: process.env.DB_USER || 'root',
    password: process.env.DB_PASSWORD || '',
    database: 'rag_healthcare_test',
    port: parseInt(process.env.DB_PORT, 10) || 3306,
  });

  const [approvedDocs] = await conn.execute(`
    SELECT d.doctor_id, d.user_id, u.email, u.full_name, d.specialization, d.qualification, d.license_number, d.experience_years, u.phone, u.staff_status
    FROM doctors d
    JOIN users u ON d.user_id = u.user_id
    WHERE u.staff_status = 'approved'
    ORDER BY d.doctor_id ASC
  `);

  console.log(`Approved doctors count: ${approvedDocs.length}`);
  console.table(approvedDocs);

  // Check appointments referencing doctors
  const [appts] = await conn.execute(`SELECT appointment_id, doctor_id, patient_id, status FROM appointments`);
  console.log(`Total appointments: ${appts.length}`);
  const doctorApptCounts = {};
  for (const a of appts) {
    doctorApptCounts[a.doctor_id] = (doctorApptCounts[a.doctor_id] || 0) + 1;
  }
  console.log('Appointments per doctor_id:', doctorApptCounts);

  // Check prescriptions referencing doctors
  const [prescs] = await conn.execute(`SELECT prescription_id, doctor_id, patient_id FROM prescriptions`);
  console.log(`Total prescriptions: ${prescs.length}`);
  const doctorPrescCounts = {};
  for (const p of prescs) {
    doctorPrescCounts[p.doctor_id] = (doctorPrescCounts[p.doctor_id] || 0) + 1;
  }
  console.log('Prescriptions per doctor_id:', doctorPrescCounts);

  await conn.end();
}

audit().catch(console.error);

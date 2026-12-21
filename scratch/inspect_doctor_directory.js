/**
 * scratch/inspect_doctor_directory.js
 * Inspects all records in rag_healthcare_test.doctors and associated users
 */
const path = require('path');
const backendDir = path.join(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend');
const mysql = require(path.join(backendDir, 'node_modules/mysql2/promise'));
require(path.join(backendDir, 'node_modules/dotenv')).config({ path: path.join(backendDir, '.env') });

async function inspectDoctors() {
  const dbName = 'rag_healthcare_test';
  console.log(`Connecting to ${dbName}...`);
  const conn = await mysql.createConnection({
    host: process.env.DB_HOST || 'localhost',
    user: process.env.DB_USER || 'root',
    password: process.env.DB_PASSWORD || '',
    database: dbName,
    port: parseInt(process.env.DB_PORT, 10) || 3306,
  });

  const [cols] = await conn.execute('DESCRIBE doctors');
  console.log('Columns in doctors:', cols.map(c => c.Field));

  const [doctors] = await conn.execute(`
    SELECT d.doctor_id, d.user_id, u.email, u.full_name, d.specialization, d.qualification, d.license_number, d.experience_years, u.phone, u.staff_status
    FROM doctors d
    LEFT JOIN users u ON d.user_id = u.user_id
    ORDER BY d.doctor_id ASC
  `);
  console.log(`Found ${doctors.length} doctor records:`);
  console.table(doctors);

  // Group by email, license_number, and full_name
  const emailMap = {};
  const licenseMap = {};
  for (const doc of doctors) {
    if (doc.email) {
      emailMap[doc.email] = (emailMap[doc.email] || 0) + 1;
    }
    if (doc.license_number) {
      licenseMap[doc.license_number] = (licenseMap[doc.license_number] || 0) + 1;
    }
  }

  console.log('Duplicate emails:', Object.entries(emailMap).filter(([_, c]) => c > 1));
  console.log('Duplicate license numbers:', Object.entries(licenseMap).filter(([_, c]) => c > 1));

  await conn.end();
  return;

  // Check for duplicate names, duplicate license numbers, duplicate user_ids
  const nameCounts = {};
  const licenseCounts = {};
  const userCounts = {};

  for (const doc of doctors) {
    nameCounts[doc.full_name] = (nameCounts[doc.full_name] || 0) + 1;
    if (doc.license_number) {
      licenseCounts[doc.license_number] = (licenseCounts[doc.license_number] || 0) + 1;
    }
    if (doc.user_id) {
      userCounts[doc.user_id] = (userCounts[doc.user_id] || 0) + 1;
    }
  }

  const duplicateNames = Object.entries(nameCounts).filter(([_, c]) => c > 1);
  const duplicateLicenses = Object.entries(licenseCounts).filter(([_, c]) => c > 1);
  const duplicateUsers = Object.entries(userCounts).filter(([_, c]) => c > 1);

  console.log('Duplicate names:', duplicateNames);
  console.log('Duplicate license numbers:', duplicateLicenses);
  console.log('Duplicate user IDs:', duplicateUsers);

  // Check doctor controller and receptionist doctor endpoints
  const [receptionistDoctors] = await conn.execute(`
    SELECT id, name, specialization, phone, email, is_available FROM receptionist_doctors
  `).catch(err => {
    return [[], null];
  });

  if (receptionistDoctors && receptionistDoctors.length > 0) {
    console.log(`Found ${receptionistDoctors.length} receptionist_doctors:`);
    console.table(receptionistDoctors);
  } else {
    console.log('No receptionist_doctors table or 0 rows.');
  }

  await conn.end();
}

inspectDoctors().catch(err => {
  console.error('Inspection failed:', err);
  process.exit(1);
});

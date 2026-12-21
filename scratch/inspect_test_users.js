const path = require('path');
const backendPath = path.resolve(__dirname, '../Portal Major P/Bhumi/Doctor portal/backend');
const mysql = require(path.join(backendPath, 'node_modules/mysql2/promise'));
require(path.join(backendPath, 'node_modules/dotenv')).config({ path: path.join(backendPath, '.env') });

(async () => {
  const conn = await mysql.createConnection({
    host: '127.0.0.1',
    user: 'root',
    password: process.env.DB_PASSWORD || 'tiger',
    database: 'rag_healthcare_test',
    port: 3306
  });

  const [patients] = await conn.execute('SELECT p.patient_id, u.full_name, p.allergies FROM patients p JOIN users u ON p.user_id = u.user_id LIMIT 5');
  console.log('PATIENTS:', patients);

  const [doctors] = await conn.execute('SELECT d.doctor_id, u.full_name, u.email FROM doctors d JOIN users u ON d.user_id = u.user_id LIMIT 5');
  console.log('DOCTORS:', doctors);

  const [links] = await conn.execute('SELECT * FROM doctor_patients LIMIT 5');
  console.log('DOCTOR_PATIENTS:', links);

  await conn.end();
})();

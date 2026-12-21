require('dotenv').config({ path: 'Portal Major P/Bhumi/Doctor portal/backend/.env' });
const db = require('./Portal Major P/Bhumi/Doctor portal/backend/src/config/db');

async function check() {
  const [rows] = await db.execute("SHOW TABLES LIKE 'password_resets'");
  console.log('TABLE EXISTS:', rows.length > 0);
  process.exit(0);
}

check().catch(err => {
  console.error(err);
  process.exit(1);
});

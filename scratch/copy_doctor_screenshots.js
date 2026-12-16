const fs = require('fs');
const path = require('path');

const brainDir = 'C:\\Users\\ABHYUDAYA\\.gemini\\antigravity-ide\\brain\\602a6171-6f35-4d6f-8c4a-7c6efc972d78';
const destDir = path.join(__dirname, '../audit_evidence/browser_verification_oct24');

const mapping = [
  { file: 'doctor_dashboard_en_1792789908608.png', name: 'doctor_dashboard_en.png' },
  { file: 'doctor_appointments_mr_1792789980200.png', name: 'doctor_appointments_mr.png' },
  { file: 'doctor_dossier_1792790016537.png', name: 'doctor_dossier.png' },
  { file: 'doctor_cds_1792790114899.png', name: 'doctor_cds.png' }
];

mapping.forEach(m => {
  const src = path.join(brainDir, m.file);
  const dst = path.join(destDir, m.name);
  if (fs.existsSync(src)) {
    fs.copyFileSync(src, dst);
    console.log(`Copied ${m.file} -> ${m.name} (${fs.statSync(dst).size} bytes)`);
  } else {
    console.warn(`Source not found: ${src}`);
  }
});

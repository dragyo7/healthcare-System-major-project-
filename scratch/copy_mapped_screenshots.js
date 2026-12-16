const fs = require('fs');
const path = require('path');

const brainDir = 'C:\\Users\\ABHYUDAYA\\.gemini\\antigravity-ide\\brain\\602a6171-6f35-4d6f-8c4a-7c6efc972d78\\.tempmediaStorage';
const destDir = path.join(__dirname, '../audit_evidence/browser_verification_oct24');

const mapping = [
  { file: 'media_1792789624782.png', name: 'auth_login_en.png' },
  { file: 'media_1792789631243.png', name: 'auth_login_hi.png' },
  { file: 'media_1792789637847.png', name: 'auth_login_mr.png' },
  { file: 'media_1792789644987.png', name: 'auth_login_gu.png' },
  { file: 'media_1792789657277.png', name: 'auth_signup_patient.png' },
  { file: 'media_1792789665489.png', name: 'auth_signup_doctor_guidance.png' },
  { file: 'media_1792789672787.png', name: 'auth_activate.png' },
  { file: 'media_1792789715942.png', name: 'patient_dashboard_en.png' },
  { file: 'media_1792789745211.png', name: 'patient_dashboard_hi.png' },
  { file: 'media_1792789757538.png', name: 'patient_appointments.png' },
  { file: 'media_1792789771296.png', name: 'patient_cds_hi.png' },
  { file: 'media_1792789798687.png', name: 'patient_cds_completed.png' }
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

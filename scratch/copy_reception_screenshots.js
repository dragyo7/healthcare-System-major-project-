const fs = require('fs');
const path = require('path');

const brainDir = 'C:\\Users\\ABHYUDAYA\\.gemini\\antigravity-ide\\brain\\602a6171-6f35-4d6f-8c4a-7c6efc972d78';
const destDir = path.join(__dirname, '../audit_evidence/browser_verification_oct24');

const mapping = [
  { file: 'receptionist_dashboard_en_1792790247403.png', name: 'receptionist_dashboard_en.png' },
  { file: 'receptionist_queue_gu_1792790293147.png', name: 'receptionist_queue_gu.png' },
  { file: 'mobile_login_view_1792790316621.png', name: 'mobile_login_view.png' }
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

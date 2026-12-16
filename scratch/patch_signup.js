const fs = require('fs');
const path = 'frontend/src/pages/Auth/Signup.jsx';
let text = fs.readFileSync(path, 'utf8');

// 1. Success message update
text = text.replace(
  ': t("Patient account registered successfully! Entering patient portal...")}',
  ': roleTab === "receptionist"\n                    ? t("Receptionist account registered successfully! Entering administrative front desk...")\n                    : t("Patient account registered successfully! Entering patient portal...")}'
);

// 2. Form open
text = text.replace(
  /\{\/\*\s*Form for Doctor & Patient\s*\*\/\}[\r\n\s]*\{roleTab === "doctor" \|\| roleTab === "patient" \? \([\r\n\s]*<form onSubmit=\{handleSubmit\}/,
  '{/* Unified Registration Form for Doctor, Patient & Receptionist */}\n            <form onSubmit={handleSubmit}'
);

// 3. Name placeholder
text = text.replace(
  'placeholder={roleTab === "doctor" ? "e.g. Dr. Priya Sharma" : "e.g. Aarav Patil"}',
  'placeholder={roleTab === "doctor" ? "e.g. Dr. Priya Sharma" : roleTab === "receptionist" ? "e.g. Pooja Verma" : "e.g. Priya Sharma"}'
);

// 4. Email placeholder
text = text.replace(
  'placeholder={roleTab === "doctor" ? "dr.priya@hospital.org" : "aarav@example.com"}',
  'placeholder={roleTab === "doctor" ? "dr.priya@hospital.org" : roleTab === "receptionist" ? "frontdesk@hospital.org" : "priya@example.com"}'
);

// 5. Submit button label
text = text.replace(
  ': t("Create Patient Account")}{" "}',
  ': roleTab === "receptionist"\n                        ? t("Register as Front Desk Staff")\n                        : t("Create Patient Account")}{" "}'
);

// 6. Remove closing ternary with receptionist guidance
text = text.replace(
  /<\/form>[\r\n\s]*\)\s*:\s*\([\r\n\s]*\/\* Receptionist Tab[\s\S]*?<\/div>[\r\n\s]*\)\}/,
  '</form>'
);

fs.writeFileSync(path, text, 'utf8');
console.log('Signup.jsx successfully patched for Receptionist direct signup!');

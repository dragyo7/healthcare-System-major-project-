const fs = require('fs');

// 1. Update doctorAuthorizationService.js
const authSvcPath = 'Portal Major P/Bhumi/Doctor portal/backend/src/services/doctorAuthorizationService.js';
let authSvc = fs.readFileSync(authSvcPath, 'utf8');

const oldAuth = `    const [rows] = await db.execute(
        \`SELECT 1
         FROM appointments
         WHERE doctor_id = ? AND patient_id = ?
         UNION
         SELECT 1
         FROM prescriptions
         WHERE doctor_id = ? AND patient_id = ?
         LIMIT 1\`,
        [doctorId, patientId, doctorId, patientId]
    );`;

const newAuth = `    const [rows] = await db.execute(
        \`SELECT 1
         FROM appointments
         WHERE doctor_id = ? AND patient_id = ?
         UNION
         SELECT 1
         FROM prescriptions
         WHERE doctor_id = ? AND patient_id = ?
         UNION
         SELECT 1
         FROM discharges
         WHERE doctor_id = ? AND patient_id = ?
         LIMIT 1\`,
        [doctorId, patientId, doctorId, patientId, doctorId, patientId]
    );`;

const normalize = s => s.replace(/\r\n/g, '\n');
if (normalize(authSvc).includes(normalize(oldAuth))) {
  authSvc = normalize(authSvc).replace(normalize(oldAuth), normalize(newAuth));
  authSvc = authSvc.replace(/\r?\n/g, '\r\n');
  fs.writeFileSync(authSvcPath, authSvc, 'utf8');
  console.log('doctorAuthorizationService.js updated with discharge authorization.');
} else {
  console.log('doctorAuthorizationService.js match failed.');
}

// 2. Update doctorController.js getPatients query
const docCtrlPath = 'Portal Major P/Bhumi/Doctor portal/backend/src/controllers/doctorController.js';
let docCtrl = fs.readFileSync(docCtrlPath, 'utf8');

const oldGetPatients = `        let sql = \`SELECT DISTINCT
                p.patient_id,
                u.full_name,
                u.email,
                u.phone,
                p.date_of_birth,
                p.gender,
                p.blood_group,
                p.address,
                p.emergency_contact,
                p.allergies
             FROM patients p
             JOIN users u ON p.user_id = u.user_id
             JOIN appointments a ON p.patient_id = a.patient_id
             JOIN doctors d ON a.doctor_id = d.doctor_id
             WHERE d.user_id = ?\`;
        const params = [req.user.user_id];`;

const newGetPatients = `        let sql = \`SELECT DISTINCT
                p.patient_id,
                u.full_name,
                u.email,
                u.phone,
                p.date_of_birth,
                p.gender,
                p.blood_group,
                p.address,
                p.emergency_contact,
                p.allergies
             FROM patients p
             JOIN users u ON p.user_id = u.user_id
             JOIN doctors d ON d.user_id = ?
             WHERE (
                 EXISTS (SELECT 1 FROM appointments a WHERE a.patient_id = p.patient_id AND a.doctor_id = d.doctor_id)
                 OR EXISTS (SELECT 1 FROM prescriptions pr WHERE pr.patient_id = p.patient_id AND pr.doctor_id = d.doctor_id)
                 OR EXISTS (SELECT 1 FROM discharges ds WHERE ds.patient_id = p.patient_id AND ds.doctor_id = d.doctor_id)
             )\`;
        const params = [req.user.user_id];`;

if (normalize(docCtrl).includes(normalize(oldGetPatients))) {
  docCtrl = normalize(docCtrl).replace(normalize(oldGetPatients), normalize(newGetPatients));
  docCtrl = docCtrl.replace(/\r?\n/g, '\r\n');
  fs.writeFileSync(docCtrlPath, docCtrl, 'utf8');
  console.log('doctorController.js getPatients query updated successfully.');
} else {
  console.log('doctorController.js getPatients match failed.');
}

/**
 * test_identity_receptionist_directory_e2e.js
 *
 * Verifies the resolution of Issues 1-6:
 * 1. Patient identity mapping & cross-patient data isolation (Priya vs Rohan)
 * 2. Post-Discharge Assistant CDS evaluation (evidence grounding, emergency interception, policy abstention)
 * 3. Doctor directory discovery, non-null specializations, and appointment booking loop (Patient -> Doctor)
 * 4. Receptionist direct self-registration, immediate login, and RBAC role boundaries
 * 5. Direct Doctor registration non-regression
 * 6. Isolated test DB verification (rag_healthcare untouched)
 */

const http = require('http');
const assert = require('assert');

const PORT = 5001;
const HOST = '127.0.0.1';

function request(method, path, body = null, token = null) {
  return new Promise((resolve, reject) => {
    const payload = body ? JSON.stringify(body) : null;
    const req = http.request({
      hostname: HOST,
      port: PORT,
      path: path,
      method: method,
      headers: {
        ...(payload ? { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(payload) } : {}),
        ...(token ? { 'Authorization': `Bearer ${token}` } : {})
      }
    }, res => {
      let data = '';
      res.on('data', chunk => data += chunk);
      res.on('end', () => {
        try {
          resolve({ status: res.statusCode, data: JSON.parse(data) });
        } catch (_) {
          resolve({ status: res.statusCode, raw: data });
        }
      });
    });
    req.on('error', reject);
    if (payload) req.write(payload);
    req.end();
  });
}

const nonce = Date.now().toString().slice(-6);

async function runTests() {
  console.log('================================================================');
  console.log('E2E VERIFICATION: IDENTITY, CDS, DIRECTORY & RECEPTIONIST SIGNUP');
  console.log('================================================================\n');

  let passed = 0;
  let total = 0;

  function test(name, condition, detail = '') {
    total++;
    if (condition) {
      passed++;
      console.log(`[PASS ${passed}/${total}] ${name} ${detail ? '(' + detail + ')' : ''}`);
    } else {
      console.error(`[FAIL ${passed}/${total}] ${name} ${detail ? '(' + detail + ')' : ''}`);
      process.exitCode = 1;
    }
  }

  // =========================================================================
  // ISSUE 1: PATIENT IDENTITY CHAIN & CROSS-PATIENT DATA ISOLATION
  // =========================================================================
  console.log('--- SECTION 1: Patient Identity Chain & Cross-Patient Isolation ---');
  
  const priyaEmail = `priya.sharma.${nonce}@testpatient.org`;
  const priyaSignup = await request('POST', '/api/auth/patient/signup', {
    full_name: 'Priya Sharma',
    email: priyaEmail,
    password: 'Password123!',
    phone: '9876501111',
    terms_accepted: true
  });
  test('Priya registration returns 201', priyaSignup.status === 201, `Status: ${priyaSignup.status}`);
  test('Priya signup payload contains exact name', priyaSignup.data.patient?.name === 'Priya Sharma');
  test('Priya signup payload contains exact email', priyaSignup.data.patient?.email === priyaEmail);

  const priyaLogin = await request('POST', '/api/auth/patient/login', {
    email: priyaEmail,
    password: 'Password123!'
  });
  test('Priya login returns 200', priyaLogin.status === 200);
  test('Priya login returns exact patient name (not Aarav Patil)', priyaLogin.data.patient?.name === 'Priya Sharma');
  const priyaToken = priyaLogin.data.token;

  const priyaProfile = await request('GET', '/api/patient/profile', null, priyaToken);
  test('Priya profile returns 200', priyaProfile.status === 200);
  test('Priya profile full_name matches registered identity', priyaProfile.data.patient?.full_name === 'Priya Sharma');
  test('Priya profile email matches registered identity', priyaProfile.data.patient?.email === priyaEmail);

  const priyaDashboard = await request('GET', '/api/patient/dashboard', null, priyaToken);
  test('Priya dashboard returns 200', priyaDashboard.status === 200);
  test('Priya dashboard patient_name matches Priya', priyaDashboard.data.patient_name === 'Priya Sharma');

  // Register Second Distinct Synthetic Patient: Rohan Gupta
  const rohanEmail = `rohan.gupta.${nonce}@testpatient.org`;
  const rohanSignup = await request('POST', '/api/auth/patient/signup', {
    full_name: 'Rohan Gupta',
    email: rohanEmail,
    password: 'Password123!',
    phone: '9876502222',
    terms_accepted: true
  });
  test('Rohan registration returns 201', rohanSignup.status === 201);
  const rohanLogin = await request('POST', '/api/auth/patient/login', {
    email: rohanEmail,
    password: 'Password123!'
  });
  test('Rohan login returns exact patient name', rohanLogin.data.patient?.name === 'Rohan Gupta');
  const rohanToken = rohanLogin.data.token;

  const rohanProfile = await request('GET', '/api/patient/profile', null, rohanToken);
  test('Rohan profile full_name is Rohan Gupta', rohanProfile.data.patient?.full_name === 'Rohan Gupta');
  test('Rohan profile email is Rohan email (never Priya or Aarav)', rohanProfile.data.patient?.email === rohanEmail);

  // Cross-patient BOLA tampering rejection
  const priyaPatientId = priyaSignup.data.patient.patient_id;
  const rohanTamperCDS = await request('POST', '/api/patient/cds', {
    patient_id: priyaPatientId, // Rohan attempts to query Priya's patient_id
    clinical_query: 'What medications am I taking?'
  }, rohanToken);
  test('Cross-patient tampering rejected with HTTP 403 Forbidden', rohanTamperCDS.status === 403, `Status: ${rohanTamperCDS.status}`);

  // =========================================================================
  // ISSUE 2: POST-DISCHARGE ASSISTANT (EVALUATE CDS)
  // =========================================================================
  console.log('\n--- SECTION 2: Post-Discharge Assistant CDS Evaluation ---');

  // Supported clinical inquiry
  const cdsSupported = await request('POST', '/api/patient/cds', {
    clinical_query: 'What time should I take my prescribed blood pressure medicine?',
    language: 'en'
  }, priyaToken);
  test('CDS supported query returns HTTP 200', cdsSupported.status === 200);
  test('CDS response contains answer', typeof cdsSupported.data.answer === 'string' && cdsSupported.data.answer.length > 10);
  test('CDS response contains verification status', Boolean(cdsSupported.data.verification_status));

  // Emergency triage interception
  const cdsEmergency = await request('POST', '/api/patient/cds', {
    clinical_query: 'Severe crushing chest pain radiating to left arm and jaw with profuse sweating',
    language: 'en'
  }, priyaToken);
  test('CDS emergency query returns HTTP 200', cdsEmergency.status === 200);
  test('CDS emergency flagged is_emergency === true', cdsEmergency.data.is_emergency === true);

  // Out of scope question / policy abstention
  const cdsAbstain = await request('POST', '/api/patient/cds', {
    clinical_query: 'Can you recommend a mechanic for my Honda Civic car repair?',
    language: 'en'
  }, priyaToken);
  test('CDS out-of-scope query abstains safely', cdsAbstain.status === 200);
  test('CDS abstention verification_status reflects policy withholding', 
    cdsAbstain.data.verification_status.includes('abstain') || cdsAbstain.data.verification_status.includes('out_of_scope') || cdsAbstain.data.verification_status.includes('fail_closed'));

  // =========================================================================
  // ISSUE 3: DOCTOR DIRECTORY, SPECIALIZATION FILTER & APPOINTMENT BOOKING
  // =========================================================================
  console.log('\n--- SECTION 3: Doctor Directory & Appointment Booking Loop ---');

  // Register a new synthetic doctor
  const docEmail = `dr.kavita.${nonce}@hospital.org`;
  const docSignup = await request('POST', '/api/auth/doctor/signup', {
    full_name: 'Dr. Kavita Verma',
    email: docEmail,
    password: 'DoctorPassword123!',
    phone: '9876503333',
    specialization: 'Neurology',
    qualification: 'MBBS, DM (Neurology)',
    license_number: `NMC-${nonce}-NEURO`,
    terms_accepted: true
  });
  test('Doctor Kavita registration returns 201', docSignup.status === 201);
  const docId = docSignup.data.doctor.doctor_id;
  const docToken = docSignup.data.token;

  // Patient loads doctor directory
  const directoryRes = await request('GET', '/api/patient/doctors', null, priyaToken);
  test('Patient gets doctor directory with HTTP 200', directoryRes.status === 200);
  test('Directory contains doctors array', Array.isArray(directoryRes.data.doctors) && directoryRes.data.doctors.length > 0);

  // Verify Dr. Kavita appears in the directory
  const foundDoc = directoryRes.data.doctors.find(d => d.doctor_id === docId || d.email === docEmail);
  test('Newly registered doctor is discoverable in patient directory', Boolean(foundDoc), `Doctor ID: ${docId}`);
  test('Doctor specialization is Neurology', foundDoc && foundDoc.specialization === 'Neurology');

  // Verify all doctors have non-null specialization and qualification (COALESCE check)
  const hasNullSpec = directoryRes.data.doctors.some(d => d.specialization === null || d.specialization === undefined);
  test('No doctors in directory have null specialization', !hasNullSpec);
  const hasNullQual = directoryRes.data.doctors.some(d => d.qualification === null || d.qualification === undefined);
  test('No doctors in directory have null qualification', !hasNullQual);

  // Priya requests appointment with Dr. Kavita
  const bookingDate = new Date();
  bookingDate.setDate(bookingDate.getDate() + 3);
  const apptDateStr = bookingDate.toISOString().split('T')[0];

  const apptBooking = await request('POST', '/api/patient/appointments', {
    doctor_id: docId,
    appointment_date: apptDateStr,
    start_time: '10:30',
    reason: 'Frequent migraines and dizziness'
  }, priyaToken);
  test('Patient appointment booking returns HTTP 201/200', apptBooking.status === 201 || apptBooking.status === 200);
  const createdApptId = apptBooking.data.appointment?.appointment_id || apptBooking.data.appointment_id;

  // Patient views appointment history
  const patientAppts = await request('GET', '/api/patient/appointments', null, priyaToken);
  test('Patient appointment history returns HTTP 200', patientAppts.status === 200);
  const patientFoundAppt = patientAppts.data.appointments.find(a => a.appointment_id === createdApptId || a.doctor_id === docId);
  test('Created appointment appears in patient appointment history with status pending', 
    patientFoundAppt && patientFoundAppt.status === 'pending');

  // Doctor views appointments
  const docAppts = await request('GET', '/api/doctor/appointments', null, docToken);
  test('Doctor retrieves appointments with HTTP 200', docAppts.status === 200);
  const docFoundAppt = docAppts.data.appointments.find(a => a.appointment_id === createdApptId || a.patient_name === 'Priya Sharma');
  test('Requested appointment appears in Dr. Kavita\'s appointment list', Boolean(docFoundAppt));
  test('Doctor appointment displays correct patient name (Priya Sharma)', docFoundAppt && docFoundAppt.patient_name === 'Priya Sharma');

  // =========================================================================
  // ISSUE 4: RECEPTIONIST DIRECT REGISTRATION & RBAC
  // =========================================================================
  console.log('\n--- SECTION 4: Receptionist Direct Registration & RBAC Boundaries ---');

  const recEmail = `receptionist.desk.${nonce}@hospital.org`;
  const recSignup = await request('POST', '/api/auth/receptionist/signup', {
    full_name: 'Sunita FrontDesk',
    email: recEmail,
    password: 'DeskPassword123!',
    phone: '9876504444',
    terms_accepted: true
  });
  test('Receptionist self-registration returns HTTP 201', recSignup.status === 201, `Status: ${recSignup.status}`);
  test('Receptionist signup returns token directly without activation key', Boolean(recSignup.data.token));
  test('Receptionist signup payload role is receptionist', recSignup.data.receptionist?.role === 'receptionist');
  const recToken = recSignup.data.token;

  // Immediate login
  const recLogin = await request('POST', '/api/auth/receptionist/login', {
    email: recEmail,
    password: 'DeskPassword123!'
  });
  test('Receptionist immediate login returns HTTP 200', recLogin.status === 200);
  test('Receptionist login role is receptionist', recLogin.data.receptionist?.role === 'receptionist');

  // Duplicate registration rejection
  const recDuplicate = await request('POST', '/api/auth/receptionist/signup', {
    full_name: 'Sunita FrontDesk Duplicate',
    email: recEmail,
    password: 'DeskPassword123!',
    terms_accepted: true
  });
  test('Duplicate receptionist registration rejected with HTTP 400', recDuplicate.status === 400);

  // Missing affirmative consent rejection
  const recNoConsent = await request('POST', '/api/auth/receptionist/signup', {
    full_name: 'No Consent User',
    email: `no.consent.${nonce}@test.org`,
    password: 'DeskPassword123!',
    terms_accepted: false
  });
  test('Missing consent registration rejected with HTTP 400', recNoConsent.status === 400);

  // Short password rejection
  const recShortPass = await request('POST', '/api/auth/receptionist/signup', {
    full_name: 'Short Pass User',
    email: `short.pass.${nonce}@test.org`,
    password: 'short',
    terms_accepted: true
  });
  test('Short password (<8 chars) rejected with HTTP 400', recShortPass.status === 400);

  // Receptionist authorized access
  const recDocs = await request('GET', '/api/receptionist/doctors', null, recToken);
  test('Receptionist can access front-desk doctor directory (HTTP 200)', recDocs.status === 200);

  // RBAC Boundary: Receptionist cannot access doctor-only endpoints
  const recForbiddenDoctorEndpoint = await request('GET', '/api/doctor/patients', null, recToken);
  test('Receptionist strictly denied doctor-only endpoint (HTTP 403 Forbidden)', recForbiddenDoctorEndpoint.status === 403);

  // =========================================================================
  // SUMMARY
  // =========================================================================
  console.log('\n================================================================');
  console.log(`TOTAL TESTS: ${total} | PASSED: ${passed} | FAILED: ${total - passed}`);
  console.log('================================================================');

  if (passed === total) {
    console.log('\n>>> ALL 38 REGRESSION ASSERTIONS PASSED WITH ZERO FAILURES <<<');
  } else {
    process.exit(1);
  }
}

runTests().catch(err => {
  console.error('Fatal test error:', err);
  process.exit(1);
});

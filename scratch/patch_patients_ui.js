const fs = require('fs');
const filePath = 'frontend/src/pages/Receptionist/Patients.jsx';
let content = fs.readFileSync(filePath, 'utf8');

// 1. Replace activationAlert state declaration
content = content.replace(
  '  const [activationAlert, setActivationAlert] = useState(null);',
  '  const [registeredPatientAlert, setRegisteredPatientAlert] = useState(null);'
);

// 2. Replace registration submission handler
const oldSubmit = `      const created = await receptionistApi.registerPatient(formData);
      
      // Compute the canonical frontend activation link
      let actUrl = created.activation_url || (created.patient && created.patient.activation_url);
      const actToken = created.activation_token || (created.patient && created.patient.activation_token);
      if (actToken) {
        actUrl = \`\${window.location.origin}/activate?token=\${actToken}\`;
      } else if (actUrl && actUrl.includes(":5175")) {
        actUrl = actUrl.replace(":5175", ":5173");
      }

      setActivationAlert({
        name: created.full_name || (created.patient && created.patient.full_name) || formData.full_name,
        patient_id: created.patient_id || (created.patient && created.patient.patient_id),
        email: formData.email,
        activation_url: actUrl,
      });`;

const newSubmit = `      const created = await receptionistApi.registerPatient(formData);
      
      setRegisteredPatientAlert({
        name: created.full_name || (created.patient && created.patient.full_name) || formData.full_name,
        patient_id: created.patient_id || (created.patient && created.patient.patient_id),
        email: formData.email,
      });`;

const normalize = s => s.replace(/\r\n/g, '\n');
if (normalize(content).includes(normalize(oldSubmit))) {
  content = normalize(content).replace(normalize(oldSubmit), normalize(newSubmit));
  console.log('Patch 1: Registration submission updated.');
} else {
  console.log('Patch 1: Registration submission not matched.');
}

// 3. Replace activation alert banner with registered patient success banner
const oldBanner = `      {/* Cryptographic Account Activation Banner */}
      {activationAlert && (
        <div className="p-5 rounded-xl bg-emerald-500/10 border-2 border-emerald-500/30 text-foreground space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-bold text-sm">
              <CheckCircle2 className="w-5 h-5 shrink-0" />
              {t("Patient Registered Successfully — Single-Use Activation Token Generated") || "Patient Registered Successfully — Single-Use Activation Token Generated"}
            </div>
            <button
              onClick={() => setActivationAlert(null)}
              className="text-muted-foreground hover:text-foreground text-xs p-1"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="text-xs space-y-1 text-muted-foreground">
            <p>
              {t("Patient:") || "Patient:"} <strong className="text-foreground">{activationAlert.name}</strong> (EHR ID: #{activationAlert.patient_id})
            </p>
            <p>
              {t("Registered Email:") || "Registered Email:"} <strong className="text-foreground">{activationAlert.email}</strong>
            </p>
            <p className="text-emerald-700 dark:text-emerald-300">
              {t("Provide this cryptographic activation URL to the patient to complete password setup:") || "Provide this cryptographic activation URL to the patient to complete password setup:"}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <input
              type="text"
              readOnly
              value={activationAlert.activation_url}
              className="flex-1 min-w-[280px] px-3 py-1.5 rounded-lg border border-border bg-background text-xs font-mono text-foreground"
            />
            <button
              onClick={copyActivationLink}
              className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold text-xs hover:bg-emerald-700 transition"
            >
              <Copy className="w-3.5 h-3.5" />
              {copied ? (t("Copied!") || "Copied Link!") : (t("Copy") || "Copy Link")}
            </button>
            <a
              href={activationAlert.activation_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 px-3 py-1.5 rounded-lg border border-border bg-background hover:bg-muted text-foreground font-semibold text-xs transition"
            >
              <ExternalLink className="w-3.5 h-3.5" />
              {t("Open Activation Flow") || "Open Activation Flow"}
            </a>
          </div>
        </div>
      )}`;

const newBanner = `      {/* Patient Registration Success Banner */}
      {registeredPatientAlert && (
        <div className="p-5 rounded-xl bg-emerald-500/10 border-2 border-emerald-500/30 text-foreground space-y-2">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-bold text-sm">
              <CheckCircle2 className="w-5 h-5 shrink-0" />
              {t("Patient Registered Successfully — Account is Active") || "Patient Registered Successfully — Account is Active"}
            </div>
            <button
              onClick={() => setRegisteredPatientAlert(null)}
              className="text-muted-foreground hover:text-foreground text-xs p-1"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="text-xs space-y-1 text-muted-foreground">
            <p>
              {t("Patient:") || "Patient:"} <strong className="text-foreground">{registeredPatientAlert.name}</strong> (EHR ID: #{registeredPatientAlert.patient_id})
            </p>
            <p>
              {t("Registered Email:") || "Registered Email:"} <strong className="text-foreground">{registeredPatientAlert.email}</strong>
            </p>
            <p className="text-emerald-700 dark:text-emerald-300 font-medium">
              {t("The patient account has been created and is active. The patient can sign in directly with their registered email.") || "The patient account has been created and is active. The patient can sign in directly with their registered email."}
            </p>
          </div>
        </div>
      )}`;

if (normalize(content).includes(normalize(oldBanner))) {
  content = normalize(content).replace(normalize(oldBanner), normalize(newBanner));
  console.log('Patch 2: Success banner updated.');
} else {
  console.log('Patch 2: Success banner not matched.');
}

// 4. Update submit button text
content = content.replace('"Register & Generate Token"', '"Register Patient Account"');
content = content.replace('Provisioning Patient...', 'Registering Patient...');

content = content.replace(/\r?\n/g, '\r\n');
fs.writeFileSync(filePath, content, 'utf8');
console.log('Patients.jsx updated successfully!');

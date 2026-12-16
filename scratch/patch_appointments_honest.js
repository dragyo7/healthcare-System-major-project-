const fs = require('fs');
const path = require('path');

const target = path.join(__dirname, '../frontend/src/pages/Patient/Appointments.jsx');
let content = fs.readFileSync(target, 'utf8');

// Normalize line endings to avoid CRLF mismatch
const isCrlf = content.includes('\r\n');
content = content.replace(/\r\n/g, '\n');

// 1. docSpec
content = content.replace(
  'const docSpec = doc.specialization || "General Medicine";',
  'const docSpec = doc.specialization || "Unspecified";'
);

// 2. selectedDoctor.specialization
content = content.replace(
  '{selectedDoctor.specialization || "General Medicine"}',
  '{selectedDoctor.specialization && selectedDoctor.specialization !== "Unspecified" ? selectedDoctor.specialization : "Specialization Unspecified"}'
);

// 3. uniqueSpecialities
const oldSpecCode = `  const uniqueSpecialities = Array.from(
    new Set([
      ...doctors.map((d) => d.specialization).filter(Boolean),
      ...standardSpecialities,
    ])
  ).sort();`;

const newSpecCode = `  const registered = doctors.map((d) => d.specialization).filter((s) => s && s !== "Unspecified");
  const hasUnspecified = doctors.some((d) => d.specialization === "Unspecified");
  const uniqueSpecialities = Array.from(new Set([...registered, ...standardSpecialities])).sort();
  if (hasUnspecified) uniqueSpecialities.push("Unspecified");`;

if (content.includes(oldSpecCode)) {
  content = content.replace(oldSpecCode, newSpecCode);
} else {
  console.log("Could not find oldSpecCode exactly, searching via regex...");
  content = content.replace(
    /const uniqueSpecialities = Array\.from\(\s*new Set\(\[\s*\.\.\.doctors\.map\(\(d\) => d\.specialization\)\.filter\(Boolean\),\s*\.\.\.standardSpecialities,\s*\]\)\s*\)\.sort\(\);/,
    newSpecCode
  );
}

// 4. Card display
const oldCardCode = `                        <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                          {doc.specialization || "General Medicine"}
                        </p>
                        {doc.qualification && (
                          <p className="text-[11px] text-slate-500 font-mono">
                            {doc.qualification}
                          </p>
                        )}`;

const newCardCode = `                        <p className={\`text-xs font-semibold \${doc.specialization === "Unspecified" ? "text-amber-600 dark:text-amber-400" : "text-emerald-700 dark:text-emerald-400"}\`}>
                          {doc.specialization && doc.specialization !== "Unspecified" ? doc.specialization : t("Specialization: Unspecified")}
                        </p>
                        {doc.qualification && doc.qualification !== "Unspecified" ? (
                          <p className="text-[11px] text-slate-500 font-mono">
                            {doc.qualification}
                          </p>
                        ) : (
                          <p className="text-[11px] text-slate-400 italic">
                            {t("Credentials pending completion")}
                          </p>
                        )}`;

if (content.includes(oldCardCode)) {
  content = content.replace(oldCardCode, newCardCode);
} else {
  console.log("Could not find oldCardCode exactly, using regex...");
  content = content.replace(
    /<p className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">\s*\{doc\.specialization \|\| "General Medicine"\}\s*<\/p>\s*\{doc\.qualification && \(\s*<p className="text-\[11px\] text-slate-500 font-mono">\s*\{doc\.qualification\}\s*<\/p>\s*\)\}/,
    newCardCode
  );
}

if (isCrlf) {
  content = content.replace(/\n/g, '\r\n');
}

fs.writeFileSync(target, content, 'utf8');
console.log("Successfully patched Appointments.jsx with honest Unspecified handling");

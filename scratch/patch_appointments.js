const fs = require('fs');
const file = 'frontend/src/pages/Patient/Appointments.jsx';
let text = fs.readFileSync(file, 'utf8');

// 1. Standard specialities + unique
const oldSpec = `  const uniqueSpecialities = Array.from(
    new Set(doctors.map((d) => d.specialization).filter(Boolean))
  );

  const filteredDoctors = doctors.filter((doc) => {
    const docName = doc.full_name || doc.name || "";
    const matchesSearch =
      docName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (doc.specialization || "").toLowerCase().includes(searchTerm.toLowerCase());
    const matchesSpeciality =
      specialityFilter === "all" || doc.specialization === specialityFilter;
    return matchesSearch && matchesSpeciality;
  });`;

const newSpec = `  const standardSpecialities = [
    "General Medicine",
    "Cardiology",
    "Endocrinology",
    "Internal Medicine",
    "Pediatrics",
    "Neurology",
    "Pulmonology",
    "Orthopedics",
  ];

  const uniqueSpecialities = Array.from(
    new Set([
      ...doctors.map((d) => d.specialization).filter(Boolean),
      ...standardSpecialities,
    ])
  ).sort();

  const filteredDoctors = doctors.filter((doc) => {
    const docName = doc.full_name || doc.name || "";
    const docSpec = doc.specialization || "General Medicine";
    const matchesSearch =
      docName.toLowerCase().includes(searchTerm.toLowerCase()) ||
      docSpec.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesSpeciality =
      specialityFilter === "all" || docSpec.toLowerCase() === specialityFilter.toLowerCase();
    return matchesSearch && matchesSpeciality;
  });`;

text = text.replace(oldSpec, newSpec);

// 2. Empty state handling
const oldEmpty = `        ) : filteredDoctors.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-800 p-8 text-center bg-white dark:bg-slate-900/50">
            <User className="h-10 w-10 text-slate-400 mx-auto mb-2" />
            <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              {t("No physicians matching criteria")}
            </p>
          </div>
        ) : (`;

const newEmpty = `        ) : error && doctors.length === 0 ? (
          <div className="rounded-2xl border border-rose-200 dark:border-rose-900/60 p-8 text-center bg-rose-50/50 dark:bg-rose-950/20">
            <AlertCircle className="h-10 w-10 text-rose-500 mx-auto mb-2" />
            <p className="text-sm font-bold text-rose-800 dark:text-rose-300">
              {t("Unable to connect to hospital doctor directory")}
            </p>
            <p className="text-xs text-rose-600 dark:text-rose-400 mt-1 max-w-md mx-auto">
              {error}
            </p>
            <button
              onClick={loadData}
              className="mt-4 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold transition-colors cursor-pointer"
            >
              {t("Retry Loading Directory")}
            </button>
          </div>
        ) : filteredDoctors.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-800 p-8 text-center bg-white dark:bg-slate-900/50">
            <User className="h-10 w-10 text-slate-400 mx-auto mb-2" />
            <p className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              {doctors.length === 0
                ? t("No registered physicians currently available in directory.")
                : t("No physicians match your search or specialization filter criteria.")}
            </p>
            {(searchTerm || specialityFilter !== "all") && (
              <button
                onClick={() => {
                  setSearchTerm("");
                  setSpecialityFilter("all");
                }}
                className="mt-3 px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-semibold hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer"
              >
                {t("Reset Filters")}
              </button>
            )}
          </div>
        ) : (`;

text = text.replace(oldEmpty, newEmpty);

fs.writeFileSync(file, text, 'utf8');
console.log('Appointments.jsx successfully updated!');

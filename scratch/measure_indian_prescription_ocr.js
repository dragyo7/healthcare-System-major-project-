/** Fields read correctly from typed Indian-format images. Wrong values are counted apart from empty ones:
 *  an empty field is filled by the doctor, a wrong one can be missed. node scratch/measure_indian_prescription_ocr.js */
const fs = require("fs");
const path = require("path");
const { performOcr, extractCandidateFields } = require("../Portal Major P/Bhumi/Doctor portal/backend/src/services/prescriptionOcrService");
const dir = path.join(__dirname, "ocr_test_assets", "indian");
const same = (a, b) => a.toLowerCase().replace(/\s+/g, "") === b.toLowerCase().replace(/\s+/g, "");

(async () => {
  const score = {};
  for (const style of ["clean", "phone", "clean, new", "phone, new"]) score[style] = { medicines: 0, missed: 0, extra: 0, fields: 0, right: 0, empty: 0, wrong: 0 };
  const pages = JSON.parse(fs.readFileSync(path.join(dir, "truth.json"), "utf8"));
  const read = [];
  for (let i = 0; i < pages.length; i += 3) { // three at a time
    read.push(...await Promise.all(pages.slice(i, i + 3).map((p) => performOcr(path.join(dir, p.file)))));
  }
  pages.forEach((p, n) => {
    const s = score[p.style];
    const left = extractCandidateFields(read[n].raw_text);
    for (const want of p.medicines) {
      s.medicines++;
      const at = left.findIndex((m) => same(m.medicine_name.slice(0, 5), want.medicine_name.slice(0, 5)));
      if (at < 0) { s.missed++; console.log(`missed  ${p.file}: ${want.medicine_name}`); continue; }
      const [got] = left.splice(at, 1);
      for (const f of ["medicine_name", "dosage", "frequency", "duration"]) {
        s.fields++;
        if (same(got[f], want[f])) s.right++;
        else if (!got[f]) { s.empty++; console.log(`empty   ${p.file}: ${want.medicine_name} ${f}, written "${want[f]}"`); }
        else { s.wrong++; console.log(`WRONG   ${p.file}: ${want.medicine_name} ${f} "${got[f]}", written "${want[f]}"`); }
      }
    }
    s.extra += left.length;
    left.forEach((m) => console.log(`extra   ${p.file}: ${JSON.stringify(m)}`));
  });
  console.table(score);
  process.exit(0);
})();

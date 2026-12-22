// Before DEC-096 the clinician override justification was prefixed to prescription notes. Patient-facing
// reads strip it from those older rows; new rows keep it in prescriptions.safety_override_reason.
const OVERRIDE_PREFIX = /^\[(EMERGENCY )?CLINICIAN OVERRIDE[^\]]*\]\s*/i;

function patientNotes(notes) {
    return notes ? notes.replace(OVERRIDE_PREFIX, "").trim() || null : notes;
}

function hasLegacyOverride(notes) {
    return Boolean(notes && OVERRIDE_PREFIX.test(notes));
}

module.exports = { OVERRIDE_PREFIX, patientNotes, hasLegacyOverride };

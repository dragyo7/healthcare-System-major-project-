import re

file_path = "Portal Major P/Bhumi/Doctor portal/backend/src/controllers/doctorController.js"

with open(file_path, "r", encoding="utf-8") as f:
    code = f.read()

# 1. Add CANONICAL_BRAND_MAP and getCanonicalDrugAliases after ALLERGY_CLASS_MAP
old_allergy_block = """const ALLERGY_CLASS_MAP = {
    penicillin: ["penicillin", "amoxicillin", "ampicillin", "augmentin", "amoxicillin-clavulanate", "piperacillin", "cloxacillin", "methicillin"],
    sulfa: ["sulfa", "sulfamethoxazole", "bactrim", "septra", "sulfasalazine", "sulfadiazine"],
    sulfonamide: ["sulfa", "sulfamethoxazole", "bactrim", "septra", "sulfasalazine", "sulfadiazine"],
    aspirin: ["aspirin", "acetylsalicylic acid", "ecosprin", "disprin", "ibuprofen", "naproxen", "nsaid"],
    nsaid: ["aspirin", "ibuprofen", "naproxen", "diclofenac", "meloxicam", "indomethacin", "celecoxib", "ketorolac"],
    statin: ["atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin", "fluvastatin"],
    macrolide: ["erythromycin", "clarithromycin", "azithromycin"]
};"""

new_allergy_block = """const ALLERGY_CLASS_MAP = {
    penicillin: ["penicillin", "amoxicillin", "ampicillin", "augmentin", "amoxicillin-clavulanate", "piperacillin", "cloxacillin", "methicillin"],
    sulfa: ["sulfa", "sulfamethoxazole", "bactrim", "septra", "sulfasalazine", "sulfadiazine"],
    sulfonamide: ["sulfa", "sulfamethoxazole", "bactrim", "septra", "sulfasalazine", "sulfadiazine"],
    aspirin: ["aspirin", "acetylsalicylic acid", "ecosprin", "disprin", "ibuprofen", "naproxen", "nsaid"],
    nsaid: ["aspirin", "ibuprofen", "naproxen", "diclofenac", "meloxicam", "indomethacin", "celecoxib", "ketorolac"],
    statin: ["atorvastatin", "simvastatin", "rosuvastatin", "pravastatin", "lovastatin", "fluvastatin"],
    macrolide: ["erythromycin", "clarithromycin", "azithromycin"]
};

const CANONICAL_BRAND_MAP = {
    lipitor: "atorvastatin",
    zocor: "simvastatin",
    crestor: "rosuvastatin",
    biaxin: "clarithromycin",
    zithromax: "azithromycin",
    keflex: "cephalexin",
    augmentin: "amoxicillin",
    amoxil: "amoxicillin",
    tylenol: "acetaminophen",
    panadol: "acetaminophen",
    paracetamol: "acetaminophen",
    advil: "ibuprofen",
    motrin: "ibuprofen",
    aleve: "naproxen",
    plavix: "clopidogrel",
    coumadin: "warfarin",
    glucophage: "metformin",
    lasix: "furosemide"
};

function getCanonicalDrugAliases(name) {
    if (!name) return [];
    const raw = String(name).toLowerCase().trim();
    const cleaned = raw.replace(/\\b\\d+(\\.\\d+)?\\s*(mg|mcg|g|ml|tab|tablet|cap|capsule)?\\b/gi, "").trim();
    const tokens = cleaned.split(/[\\s,\\-_/]+/).filter(t => t.length > 2);
    const aliases = new Set([raw, cleaned, ...tokens]);
    for (const token of Array.from(aliases)) {
        if (CANONICAL_BRAND_MAP[token]) {
            aliases.add(CANONICAL_BRAND_MAP[token]);
        }
    }
    return Array.from(aliases);
}"""

assert old_allergy_block in code, "old_allergy_block not found"
code = code.replace(old_allergy_block, new_allergy_block, 1)

# 2. Update computePrescriptionPayloadHash
old_hash_func = """function computePrescriptionPayloadHash(patient_id, diagnosis, notes, medicines) {
    const normalizedMedicines = (medicines || []).map(m => ({
        medicine_name: (m.medicine_name || "").trim().toLowerCase(),
        dosage: (m.dosage || "").trim().toLowerCase(),
        frequency: (m.frequency || "").trim().toLowerCase(),
        duration: (m.duration || "").trim().toLowerCase(),
        instructions: (m.instructions || "").trim().toLowerCase()
    })).sort((a, b) => a.medicine_name.localeCompare(b.medicine_name));

    const canonical = {
        patient_id: Number(patient_id),
        diagnosis: (diagnosis || "").trim().toLowerCase(),
        notes: (notes || "").trim().toLowerCase(),
        medicines: normalizedMedicines
    };

    return crypto.createHash("sha256").update(JSON.stringify(canonical)).digest("hex");
}"""

new_hash_func = """function computePrescriptionPayloadHash(patient_id, diagnosis, notes, medicines) {
    const normalizedMedicines = (medicines || []).map(m => ({
        medicine_name: (m.medicine_name || "").trim().toLowerCase(),
        dosage: (m.dosage || "").trim().toLowerCase(),
        frequency: (m.frequency || "").trim().toLowerCase(),
        duration: (m.duration || "").trim().toLowerCase(),
        instructions: (m.instructions || "").trim().toLowerCase()
    })).sort((a, b) => a.medicine_name.localeCompare(b.medicine_name));

    let cleanNotes = (notes || "").trim();
    cleanNotes = cleanNotes.replace(/^\\[(EMERGENCY )?CLINICIAN OVERRIDE[^\\]]*\\]\\s*/i, "").trim().toLowerCase();

    const canonical = {
        patient_id: Number(patient_id),
        diagnosis: (diagnosis || "").trim().toLowerCase(),
        notes: cleanNotes,
        medicines: normalizedMedicines
    };

    return crypto.createHash("sha256").update(JSON.stringify(canonical)).digest("hex");
}"""

assert old_hash_func in code, "old_hash_func not found"
code = code.replace(old_hash_func, new_hash_func, 1)

# 3. Update getDoctorDashboard activeMeds and recentPatients last_visit
old_active_meds = """        // Active medications prescribed by this doctor
        const [activeMeds] = await db.execute(
            `SELECT COUNT(DISTINCT pm.medicine_id) AS active_prescriptions
             FROM prescription_medicines pm
             JOIN prescriptions p ON pm.prescription_id = p.prescription_id
             WHERE p.doctor_id = ?`,
            [doctorId]
        );"""

new_active_meds = """        // Active medications prescribed by this doctor (within 30 days)
        const [activeMeds] = await db.execute(
            `SELECT COUNT(DISTINCT pm.medicine_id) AS active_prescriptions
             FROM prescription_medicines pm
             JOIN prescriptions p ON pm.prescription_id = p.prescription_id
             WHERE p.doctor_id = ?
             AND p.prescription_date >= DATE_SUB(CURDATE(), INTERVAL 30 DAY)`,
            [doctorId]
        );"""

assert old_active_meds in code, "old_active_meds not found"
code = code.replace(old_active_meds, new_active_meds, 1)

old_recent_patients = """        // Recent authorized patients
        const [recentPatients] = await db.execute(
            `SELECT pt.patient_id, u.full_name, u.email, u.phone,
                    pt.gender, pt.date_of_birth, pt.allergies,
                    MAX(a.appointment_date) AS last_visit
             FROM patients pt
             JOIN users u ON pt.user_id = u.user_id
             LEFT JOIN appointments a ON pt.patient_id = a.patient_id AND a.doctor_id = ?"""

new_recent_patients = """        // Recent authorized patients
        const [recentPatients] = await db.execute(
            `SELECT pt.patient_id, u.full_name, u.email, u.phone,
                    pt.gender, pt.date_of_birth, pt.allergies,
                    MAX(CASE WHEN a.status = 'completed' AND a.appointment_date <= CURDATE() THEN a.appointment_date ELSE NULL END) AS last_visit
             FROM patients pt
             JOIN users u ON pt.user_id = u.user_id
             LEFT JOIN appointments a ON pt.patient_id = a.patient_id AND a.doctor_id = ?"""

assert old_recent_patients in code, "old_recent_patients not found"
code = code.replace(old_recent_patients, new_recent_patients, 1)

# 4. Update getPatientDetails
old_patient_details = """        // Medical reports
        const [reports] = await db.execute(
            `SELECT
                report_id,
                report_type,
                report_name,
                report_date,
                report_summary,
                file_path
             FROM medical_reports
             WHERE patient_id = ?
             ORDER BY report_date DESC`,
            [patientId]
        );

        // Previous prescriptions
        const [prescriptions] = await db.execute(
            `SELECT
                pr.prescription_id,
                pr.diagnosis,
                pr.prescription_date,
                pr.notes,
                pm.medicine_name,
                pm.dosage,
                pm.frequency,
                pm.duration,
                pm.instructions
             FROM prescriptions pr
             LEFT JOIN prescription_medicines pm
                ON pr.prescription_id = pm.prescription_id
             WHERE pr.patient_id = ?
             ORDER BY pr.prescription_date DESC`,
            [patientId]
        );

        // Appointment history
        const [appointments] = await db.execute(
            `SELECT
                appointment_id,
                appointment_date,
                start_time,
                end_time,
                reason,
                status
             FROM appointments
             WHERE patient_id = ?
             ORDER BY appointment_date DESC, start_time DESC`,
            [patientId]
        );

        res.status(200).json({
            patient: patient[0],
            medical_history: medicalHistory,
            symptoms: symptoms,
            medical_reports: reports,
            prescriptions: prescriptions,
            appointments: appointments
        });"""

new_patient_details = """        // Medical reports
        const [reports] = await db.execute(
            `SELECT
                report_id,
                report_type,
                report_name,
                report_date,
                report_summary,
                file_path
             FROM medical_reports
             WHERE patient_id = ?
             ORDER BY report_date DESC`,
            [patientId]
        );

        // Previous prescriptions
        const [prescriptions] = await db.execute(
            `SELECT
                pr.prescription_id,
                pr.diagnosis,
                pr.prescription_date,
                pr.notes,
                pm.medicine_name,
                pm.dosage,
                pm.frequency,
                pm.duration,
                pm.instructions
             FROM prescriptions pr
             LEFT JOIN prescription_medicines pm
                ON pr.prescription_id = pm.prescription_id
             WHERE pr.patient_id = ?
             ORDER BY pr.prescription_date DESC`,
            [patientId]
        );

        // Group prescriptions and medicines
        const rxMap = new Map();
        for (const row of prescriptions) {
            if (!rxMap.has(row.prescription_id)) {
                rxMap.set(row.prescription_id, {
                    prescription_id: row.prescription_id,
                    diagnosis: row.diagnosis,
                    prescription_date: row.prescription_date,
                    created_at: row.prescription_date,
                    notes: row.notes,
                    medicines: []
                });
            }
            if (row.medicine_name) {
                rxMap.get(row.prescription_id).medicines.push({
                    medicine_name: row.medicine_name,
                    dosage: row.dosage,
                    frequency: row.frequency,
                    duration: row.duration,
                    instructions: row.instructions
                });
            }
        }
        const groupedPrescriptions = Array.from(rxMap.values());

        // Appointment history
        const [appointments] = await db.execute(
            `SELECT
                appointment_id,
                appointment_date,
                start_time,
                end_time,
                reason,
                status
             FROM appointments
             WHERE patient_id = ?
             ORDER BY appointment_date DESC, start_time DESC`,
            [patientId]
        );

        // Query latest discharge record
        const [dischargeRows] = await db.execute(
            `SELECT d.*, u.full_name AS doctor_name
             FROM discharges d
             JOIN doctors doc ON d.doctor_id = doc.doctor_id
             JOIN users u ON doc.user_id = u.user_id
             WHERE d.patient_id = ?
             ORDER BY d.discharge_date DESC LIMIT 1`,
            [patientId]
        );

        const patientData = patient[0] ? {
            ...patient[0],
            dob: patient[0].date_of_birth
        } : null;

        const mappedSymptoms = symptoms.map(s => ({
            ...s,
            symptom_name: s.symptoms || s.description || "Unspecified symptom",
            onset_date: s.reported_date
        }));

        res.status(200).json({
            patient: patientData,
            medical_history: medicalHistory,
            symptoms: mappedSymptoms,
            medical_reports: reports,
            prescriptions: groupedPrescriptions,
            appointments: appointments,
            discharge: dischargeRows[0] || null
        });"""

assert old_patient_details in code, "old_patient_details not found"
code = code.replace(old_patient_details, new_patient_details, 1)

# 5. Update executePrescriptionSafetyGateAndPersist
old_safety_gate = """        // Atomic Idempotency: Acquire per-(doctor, patient) advisory lock to serialize concurrent submissions
        lockName = `rx_lock_${doctorId}_${patientId}`;
        try {
            const [lockRes] = await connection.execute('SELECT GET_LOCK(?, 10) AS acquired', [lockName]);
            lockAcquired = lockRes[0]?.acquired === 1;
        } catch (lockErr) {
            console.error("Prescription concurrency lock error:", lockErr.message);
            return {
                status: 503,
                data: {
                    message: "Service temporarily unavailable due to concurrency lock error. Please retry.",
                    error: "CONCURRENCY_LOCK_ERROR"
                }
            };
        }

        if (!lockAcquired) {
            return {
                status: 503,
                data: {
                    message: "Unable to obtain prescription lock within timeout. Please retry.",
                    error: "CONCURRENCY_TIMEOUT"
                }
            };
        }

        // If this is an OCR confirmation, ensure it has not already been confirmed under this lock
        if (source === "ocr_confirmation" && ocrJobId) {
            const [existingJobRows] = await connection.execute(
                `SELECT review_status, confirmed_prescription_id FROM prescription_ocr_jobs WHERE job_id = ?`,
                [ocrJobId]
            );
            if (existingJobRows.length > 0 && existingJobRows[0].review_status === "confirmed") {
                return {
                    status: 200,
                    data: {
                        message: "Duplicate confirmation prevented: OCR prescription already confirmed.",
                        prescription_id: existingJobRows[0].confirmed_prescription_id,
                        duplicate_prevented: true,
                        ocr_already_confirmed: true
                    }
                };
            }
        }

        // 1. If Idempotency-Key is provided, check existing idempotency records for this doctor
        if (idempotencyKey) {
            const [existingKeys] = await connection.execute(
                `SELECT idempotency_key, doctor_id, patient_id, request_hash, prescription_id, response_body
                 FROM prescription_idempotency_keys
                 WHERE idempotency_key = ? AND doctor_id = ?`,
                [idempotencyKey, doctorId]
            );

            if (existingKeys.length > 0) {
                const existing = existingKeys[0];
                if (existing.request_hash === requestHash) {
                    // Exact replay: return cached response
                    let parsedResponse = {};
                    try {
                        parsedResponse = typeof existing.response_body === "string"
                            ? JSON.parse(existing.response_body)
                            : existing.response_body;
                    } catch (e) {
                        parsedResponse = { prescription_id: existing.prescription_id };
                    }
                    return {
                        status: 200,
                        data: {
                            ...parsedResponse,
                            prescription_id: existing.prescription_id,
                            duplicate_prevented: true,
                            idempotent_replay: true
                        }
                    };
                } else {
                    // Reused key with different payload: 409 Conflict
                    return {
                        status: 409,
                        data: {
                            message: "Idempotency key reused with different request payload",
                            error: "IDEMPOTENCY_CONFLICT"
                        }
                    };
                }
            }
        }"""

new_safety_gate = """        // Concurrency lock scoped to OCR job, idempotency key, or (doctor, patient)
        if (source === "ocr_confirmation" && ocrJobId) {
            lockName = `rx_ocr_job_${ocrJobId}`;
        } else if (idempotencyKey) {
            lockName = `rx_idemp_${doctorId}_${idempotencyKey}`;
        } else {
            lockName = `rx_lock_${doctorId}_${patientId}`;
        }

        try {
            const [lockRes] = await connection.execute('SELECT GET_LOCK(?, 10) AS acquired', [lockName]);
            lockAcquired = lockRes[0]?.acquired === 1;
        } catch (lockErr) {
            console.error("Prescription concurrency lock error:", lockErr.message);
            return {
                status: 503,
                data: {
                    message: "Service temporarily unavailable due to concurrency lock error. Please retry.",
                    error: "CONCURRENCY_LOCK_ERROR"
                }
            };
        }

        if (!lockAcquired) {
            return {
                status: 503,
                data: {
                    message: "Unable to obtain prescription lock within timeout. Please retry.",
                    error: "CONCURRENCY_TIMEOUT"
                }
            };
        }

        // If this is an OCR confirmation, ensure it has not already been confirmed under this lock
        if (source === "ocr_confirmation" && ocrJobId) {
            const [existingJobRows] = await connection.execute(
                `SELECT review_status, confirmed_prescription_id FROM prescription_ocr_jobs WHERE job_id = ?`,
                [ocrJobId]
            );
            if (existingJobRows.length > 0 && existingJobRows[0].review_status === "confirmed") {
                return {
                    status: 200,
                    data: {
                        message: "Duplicate confirmation prevented: OCR prescription already confirmed.",
                        prescription_id: existingJobRows[0].confirmed_prescription_id,
                        duplicate_prevented: true,
                        ocr_already_confirmed: true
                    }
                };
            }
        }

        // 1. If Idempotency-Key is provided, check existing idempotency records for this doctor
        if (idempotencyKey) {
            const [existingKeys] = await connection.execute(
                `SELECT idempotency_key, doctor_id, patient_id, request_hash, prescription_id, response_body
                 FROM prescription_idempotency_keys
                 WHERE idempotency_key = ? AND doctor_id = ?`,
                [idempotencyKey, doctorId]
            );

            if (existingKeys.length > 0) {
                const existing = existingKeys[0];
                if (existing.request_hash === requestHash && Number(existing.patient_id) === Number(patientId)) {
                    // Exact replay: return cached response
                    let parsedResponse = {};
                    try {
                        parsedResponse = typeof existing.response_body === "string"
                            ? JSON.parse(existing.response_body)
                            : existing.response_body;
                    } catch (e) {
                        parsedResponse = { prescription_id: existing.prescription_id };
                    }
                    return {
                        status: 200,
                        data: {
                            ...parsedResponse,
                            prescription_id: existing.prescription_id,
                            duplicate_prevented: true,
                            idempotent_replay: true
                        }
                    };
                } else {
                    // Reused key with different payload or patient: 409 Conflict
                    return {
                        status: 409,
                        data: {
                            message: "Idempotency key reused with different request payload or patient",
                            error: "IDEMPOTENCY_CONFLICT"
                        }
                    };
                }
            }
        }"""

assert old_safety_gate in code, "old_safety_gate not found"
code = code.replace(old_safety_gate, new_safety_gate, 1)

# 6. Update severe DDI filter and fail-closed check
old_ddi_filter = """                // Filter for major/critical interactions that involve at least one candidate medication being prescribed
                const candidateNamesLower = candidateMedNames.map(n => n.toLowerCase().trim());
                const major = (screenRes.interactions || []).filter(i => {
                    if (!["major", "critical", "high"].includes(String(i.severity).toLowerCase())) {
                        return false;
                    }
                    const pair = (i.drug_pair || []).map(p => String(p).toLowerCase().trim());
                    return pair.some(d => candidateNamesLower.some(c => c.includes(d) || d.includes(c)));
                });
                if (major.length > 0) {
                    severeInteractions = major;
                }
            }
        } catch (screenErr) {
            console.warn("Server-side prescription safety revalidation warning:", screenErr.message);
            safetyScreenFailed = true;
        }

        // STRICT SAFETY INVARIANT 1: Documented patient allergy contraindications CANNOT be bypassed under any circumstances
        if (contraindications.length > 0) {
            return {
                status: 422,
                data: {
                    message: "Prescription strictly blocked by clinical safety boundary: Documented patient allergy contraindications cannot be overridden.",
                    rule_id: "ALLERGY_RULE",
                    contraindications,
                    cannot_override: true
                }
            };
        }

        // STRICT SAFETY INVARIANT 2: Fail-closed if safety service is unreachable without documented emergency override
        if (safetyScreenFailed) {
            const hasValidServiceOverride = safetyOverride === true &&
                typeof safetyOverrideReason === "string" &&
                safetyOverrideReason.trim().length >= 10;

            if (!hasValidServiceOverride) {
                return {
                    status: 503,
                    data: {
                        message: "Clinical safety verification service unavailable. Cannot verify safety of proposed prescription without documented clinician emergency override.",
                        error: "SAFETY_SERVICE_UNAVAILABLE",
                        requires_clinician_reason: true
                    }
                };
            }
        }"""

new_ddi_filter = """                // Filter for major/critical interactions that involve at least one candidate medication being prescribed (with canonical alias expansion)
                const candidateAliases = candidateMedNames.flatMap(n => getCanonicalDrugAliases(n));
                const major = (screenRes.interactions || []).filter(i => {
                    if (!["major", "critical", "high"].includes(String(i.severity).toLowerCase())) {
                        return false;
                    }
                    const pair = (i.drug_pair || []).map(p => String(p).toLowerCase().trim());
                    return pair.some(d => candidateAliases.some(c => c === d || c.includes(d) || d.includes(c)));
                });
                if (major.length > 0) {
                    severeInteractions = major;
                }
            }
        } catch (screenErr) {
            console.warn("Server-side prescription safety revalidation warning:", screenErr.message);
            safetyScreenFailed = true;
        }

        // STRICT SAFETY INVARIANT 1: Documented patient allergy contraindications CANNOT be bypassed under any circumstances
        if (contraindications.length > 0) {
            return {
                status: 422,
                data: {
                    message: "Prescription strictly blocked by clinical safety boundary: Documented patient allergy contraindications cannot be overridden.",
                    rule_id: "ALLERGY_RULE",
                    contraindications,
                    cannot_override: true
                }
            };
        }

        // STRICT SAFETY INVARIANT 2: Fail-closed if safety service is unreachable (cannot bypass via text override)
        if (safetyScreenFailed) {
            return {
                status: 503,
                data: {
                    message: "Clinical safety verification service unavailable. Cannot verify safety of proposed prescription.",
                    error: "SAFETY_SERVICE_UNAVAILABLE"
                }
            };
        }"""

assert old_ddi_filter in code, "old_ddi_filter not found"
code = code.replace(old_ddi_filter, new_ddi_filter, 1)

# 7. Update atomic OCR confirmation and pure INSERT for idempotency
old_ocr_confirm = """        // If from OCR confirmation, update OCR job record
        if (source === "ocr_confirmation" && ocrJobId) {
            await connection.execute(
                `UPDATE prescription_ocr_jobs
                 SET review_status = 'confirmed', confirmed_prescription_id = ?
                 WHERE job_id = ?`,
                [prescriptionId, ocrJobId]
            );
        }

        const successResponse = {
            message: source === "ocr_confirmation"
                ? "Prescription successfully reviewed and created"
                : "Prescription created successfully",
            prescription_id: prescriptionId,
            ...(ocrJobId ? { job_id: ocrJobId, medicines_count: medicines.length } : {}),
            ...(idempotencyKey ? { idempotency_key: idempotencyKey } : {})
        };

        // Persist idempotency record if key was provided
        if (idempotencyKey) {
            await connection.execute(
                `INSERT INTO prescription_idempotency_keys
                 (idempotency_key, doctor_id, patient_id, request_hash, prescription_id, response_body)
                 VALUES (?, ?, ?, ?, ?, ?)
                 ON DUPLICATE KEY UPDATE response_body = VALUES(response_body)`,
                [
                    idempotencyKey,
                    doctorId,
                    patientId,
                    requestHash,
                    prescriptionId,
                    JSON.stringify(successResponse)
                ]
            );
        }"""

new_ocr_confirm = """        // If from OCR confirmation, update OCR job record atomically
        if (source === "ocr_confirmation" && ocrJobId) {
            const [updateJobRes] = await connection.execute(
                `UPDATE prescription_ocr_jobs
                 SET review_status = 'confirmed', confirmed_prescription_id = ?, confirmed_by_doctor_id = ?
                 WHERE job_id = ? AND review_status != 'confirmed'`,
                [prescriptionId, doctorId, ocrJobId]
            );
            if (updateJobRes.affectedRows === 0) {
                await connection.rollback();
                return {
                    status: 409,
                    data: {
                        message: "OCR job has already been confirmed by another clinician",
                        error: "OCR_ALREADY_CONFIRMED"
                    }
                };
            }
        }

        const successResponse = {
            message: source === "ocr_confirmation"
                ? "Prescription successfully reviewed and created"
                : "Prescription created successfully",
            prescription_id: prescriptionId,
            ...(ocrJobId ? { job_id: ocrJobId, medicines_count: medicines.length } : {}),
            ...(idempotencyKey ? { idempotency_key: idempotencyKey } : {})
        };

        // Persist idempotency record if key was provided (pure INSERT without overwrite)
        if (idempotencyKey) {
            await connection.execute(
                `INSERT INTO prescription_idempotency_keys
                 (idempotency_key, doctor_id, patient_id, request_hash, prescription_id, response_body)
                 VALUES (?, ?, ?, ?, ?, ?)`,
                [
                    idempotencyKey,
                    doctorId,
                    patientId,
                    requestHash,
                    prescriptionId,
                    JSON.stringify(successResponse)
                ]
            );
        }"""

assert old_ocr_confirm in code, "old_ocr_confirm not found"
code = code.replace(old_ocr_confirm, new_ocr_confirm, 1)

# 8. Update createAppointment with interval overlap check
old_create_appt = """        // Create appointment
        const [result] = await db.execute(
            `INSERT INTO appointments
             (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
             VALUES (?, ?, ?, ?, ?, ?, 'scheduled')`,
            [
                doctorId,
                patient_id,
                appointment_date,
                start_time,
                end_time || null,
                reason || null
            ]
        );"""

new_create_appt = """        // Compute effective end time
        let effectiveEndTime = end_time;
        if (!effectiveEndTime) {
            const [sh, sm] = start_time.split(":").map(Number);
            const totalMins = (sh || 0) * 60 + (sm || 0) + 30;
            const eh = Math.floor(totalMins / 60) % 24;
            const em = totalMins % 60;
            effectiveEndTime = `${String(eh).padStart(2, "0")}:${String(em).padStart(2, "0")}:00`;
        }

        // Interval overlap check for doctor and patient
        const [conflictAppointments] = await db.execute(
            `SELECT appointment_id, doctor_id, patient_id
             FROM appointments
             WHERE appointment_date = ?
               AND status IN ('pending', 'scheduled', 'confirmed')
               AND (doctor_id = ? OR patient_id = ?)
               AND (start_time < ? AND COALESCE(end_time, ADDTIME(start_time, '00:30:00')) > ?)`,
            [appointment_date, doctorId, patient_id, effectiveEndTime, start_time]
        );

        if (conflictAppointments.length > 0) {
            const conflict = conflictAppointments[0];
            const isDoc = conflict.doctor_id === doctorId;
            return res.status(409).json({
                message: isDoc
                    ? "Appointment time conflict: Doctor already has an overlapping appointment in this interval."
                    : "Appointment time conflict: Patient already has an overlapping appointment in this interval.",
                error: "APPOINTMENT_CONFLICT",
                conflicting_appointment_id: conflict.appointment_id
            });
        }

        // Create appointment
        const [result] = await db.execute(
            `INSERT INTO appointments
             (doctor_id, patient_id, appointment_date, start_time, end_time, reason, status)
             VALUES (?, ?, ?, ?, ?, ?, 'scheduled')`,
            [
                doctorId,
                patient_id,
                appointment_date,
                start_time,
                end_time || null,
                reason || null
            ]
        );"""

assert old_create_appt in code, "old_create_appt not found"
code = code.replace(old_create_appt, new_create_appt, 1)

# 9. Update updateAppointmentStatus with interval overlap check
old_update_appt = """        const allowed = validTransitions[currentStatus] || [];
        if (!allowed.includes(newStatus)) {
            return res.status(400).json({
                message: `Invalid appointment status transition: Cannot transition appointment from '${currentStatus}' to '${newStatus}'.`
            });
        }

        // Update status
        await db.execute(
            `UPDATE appointments
             SET status = ?
             WHERE appointment_id = ?`,
            [newStatus, appointmentId]
        );"""

new_update_appt = """        const allowed = validTransitions[currentStatus] || [];
        if (!allowed.includes(newStatus)) {
            return res.status(400).json({
                message: `Invalid appointment status transition: Cannot transition appointment from '${currentStatus}' to '${newStatus}'.`
            });
        }

        // Interval overlap check on status transition to scheduled or confirmed
        if (["scheduled", "confirmed"].includes(newStatus)) {
            const apptDate = appointment.appointment_date;
            const apptStart = appointment.start_time;
            let apptEnd = appointment.end_time;
            if (!apptEnd && apptStart) {
                const [sh, sm] = String(apptStart).split(":").map(Number);
                const totalMins = (sh || 0) * 60 + (sm || 0) + 30;
                const eh = Math.floor(totalMins / 60) % 24;
                const em = totalMins % 60;
                apptEnd = `${String(eh).padStart(2, "0")}:${String(em).padStart(2, "0")}:00`;
            }

            if (apptDate && apptStart && apptEnd) {
                const [conflicts] = await db.execute(
                    `SELECT appointment_id, doctor_id, patient_id
                     FROM appointments
                     WHERE appointment_date = ?
                       AND appointment_id != ?
                       AND status IN ('pending', 'scheduled', 'confirmed')
                       AND (doctor_id = ? OR patient_id = ?)
                       AND (start_time < ? AND COALESCE(end_time, ADDTIME(start_time, '00:30:00')) > ?)`,
                    [apptDate, appointmentId, doctorId, appointment.patient_id, apptEnd, apptStart]
                );

                if (conflicts.length > 0) {
                    return res.status(409).json({
                        message: "Cannot confirm or schedule appointment: interval conflict with another active appointment.",
                        error: "APPOINTMENT_CONFLICT",
                        conflicting_appointment_id: conflicts[0].appointment_id
                    });
                }
            }
        }

        // Update status
        await db.execute(
            `UPDATE appointments
             SET status = ?
             WHERE appointment_id = ?`,
            [newStatus, appointmentId]
        );"""

assert old_update_appt in code, "old_update_appt not found"
code = code.replace(old_update_appt, new_update_appt, 1)

with open(file_path, "w", encoding="utf-8") as f:
    f.write(code)

print("SUCCESS: doctorController.js updated with all patches!")

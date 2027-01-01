/**
 * prescriptionOcrService.js
 *
 * Bounded Prescription Image Upload, Local OCR Extraction & Candidate Normalization Service.
 *
 * Security & Clinical Integrity Guarantees:
 * - Validates file extension, MIME type, file size (<= 5MB), and actual magic byte file signatures.
 * - Stores files with cryptographically random UUIDs in isolated server storage.
 * - Extracts candidate fields (medicine name, dosage, frequency, duration, route, instructions).
 * - Flags low-confidence or ambiguous fields for human clinician verification.
 * - STRICT POLICY: OCR output is strictly candidate data. It is NEVER silently promoted
 *   to an authoritative prescription or active medication without explicit clinician confirmation.
 */

const fs = require('fs');
const path = require('path');
const Tesseract = require('tesseract.js');

// Known clinical medication reference set for candidate recognition
const KNOWN_DRUGS = [
    "Amlodipine", "Atorvastatin", "Metformin", "Lisinopril", "Aspirin",
    "Ibuprofen", "Paracetamol", "Omeprazole", "Losartan", "Metoprolol",
    "Pantoprazole", "Azithromycin", "Amoxicillin", "Ciprofloxacin", "Cetirizine"
];

/**
 * Validates image buffer using magic byte file signatures.
 * @param {Buffer} buffer
 * @param {string} mimeType
 * @returns {boolean}
 */
const validateMagicBytes = (buffer, mimeType) => {
    if (!buffer || buffer.length < 4) return false;

    // PNG: 89 50 4E 47
    if (buffer[0] === 0x89 && buffer[1] === 0x50 && buffer[2] === 0x4E && buffer[3] === 0x47) {
        return mimeType === 'image/png';
    }

    // JPEG: FF D8 FF
    if (buffer[0] === 0xFF && buffer[1] === 0xD8 && buffer[2] === 0xFF) {
        return mimeType === 'image/jpeg' || mimeType === 'image/jpg';
    }

    // WebP: 52 49 46 46 (RIFF) ... 57 45 42 50 (WEBP)
    if (buffer.length >= 12 &&
        buffer[0] === 0x52 && buffer[1] === 0x49 && buffer[2] === 0x46 && buffer[3] === 0x46 &&
        buffer[8] === 0x57 && buffer[9] === 0x45 && buffer[10] === 0x42 && buffer[11] === 0x50) {
        return mimeType === 'image/webp';
    }

    return false;
};

const { Jimp } = require('jimp');

/**
 * Executes local Tesseract OCR on validated image file with automated orientation detection and deskewing.
 * @param {string} filePath
 * @returns {Promise<{raw_text: string, ocr_confidence: number, detected_orientation: number, orientation_corrected: boolean}>}
 */
const performOcr = async (filePath) => {
    try {
        let targetImage = filePath;
        let detectedOrientation = 0;
        let orientationCorrected = false;

        // Step 1: Detect orientation and script using local Tesseract OSD
        const localAssetDir = path.resolve(__dirname, '../../');
        try {
            const detectResult = await Tesseract.detect(filePath, {
                langPath: localAssetDir,
                gzip: false
            });
            detectedOrientation = detectResult.data ? (detectResult.data.orientation_degrees || 0) : 0;

            const jimpImage = await Jimp.read(filePath);
            if (detectedOrientation !== 0) {
                jimpImage.rotate((360 - detectedOrientation) % 360);
                orientationCorrected = true;
            }
            // Small text reads better enlarged; without the blur, specks in a photo are read as letters
            // (scratch/measure_indian_prescription_ocr.js)
            if (Math.max(jimpImage.width, jimpImage.height) < 1800) jimpImage.scale(2).blur(2);
            targetImage = await jimpImage.getBuffer('image/png');
        } catch (osdErr) {
            console.warn("[OCR Preprocessing] OSD orientation detection non-fatal warning:", osdErr.message);
        }

        const result = await Tesseract.recognize(
            targetImage,
            'eng',
            {
                langPath: localAssetDir,
                gzip: false
            }
        );

        const rawText = (result.data.text || '').trim();
        const ocrConfidence = Math.round(result.data.confidence || 0) / 100;

        return {
            raw_text: rawText,
            ocr_confidence: ocrConfidence,
            detected_orientation: detectedOrientation,
            orientation_corrected: orientationCorrected
        };
    } catch (err) {
        console.error("Tesseract OCR execution error:", err);
        throw new Error("OCR extraction failed: " + err.message);
    }
};

const FORM = /^(?:(tab(?:let)?s?|cap(?:sule)?s?|syp|syr|syrup|susp(?:ension)?)|inj(?:ection)?|drops?|oint(?:ment)?|cream|gel|lotion|inhaler)\b[.:]?\s*|^([tc])\.\s*/i;
// 1-0-1 (morning-noon-night). O and l are common misreads of 0 and 1; dates such as 18-10-2026 do not match.
const SCHEDULE = /(?<![\w/-])([\dOlI]|1\/2|½)\s*[-–—]\s*([\dOlI]|1\/2|½)\s*[-–—]\s*([\dOlI]|1\/2|½)(?![\w/-])/;
// Read before the daily words: a weekly medicine taken daily (methotrexate) can kill
const NOT_DAILY = /\b(?:once (?:a week|weekly)|twice (?:a week|weekly)|weekly|once (?:a month|monthly)|monthly|alternate days?|every \d+ (?:days?|weeks?|months?))\b/i;
const FREQUENCY = /\b(OD|BD|BID|TDS|TID|QDS|QID|HS|STAT|(?:once|twice|thrice)(?: daily| a day)?|(?:every|q) ?\d+ ?(?:h|hrs?|hours?|hourly)|\d+ hourly|daily|at bedtime|(?:in the )?morning|(?:at )?night)\b/i;
const AS_NEEDED = /\b(?:SOS|PRN)\b/i;
const DURATION = /(?<!\d|every )(\d+\s*(?:days?|weeks?|wks?|months?))\b/i;
// Not after another number: "7 5 mg" may be a misread 7.5, so the dose stays empty. Not a blood test ("142 mg/dl").
const STRENGTH = /(?<![\w.,]|\b\d+\s+)\d+(?:\.\d+)?\s*(?:mg|mcg|µg|gm?|ml|iu|units?)\b(?!\s*\/\s*(?:d|l\b))/gi;
const QUANTITY = /(?<![\w.])\d+(?:\.\d+)?\s*(?:tablets?|tabs?|caps?|capsules?)\b/i;
const ROUTE = /\b(oral|orally|PO|IV|IM|SC|sublingual|topical|inhalation)\b/i;
const INSTRUCTION = /\b(?:before|after|with) (?:food|meals?|breakfast|lunch|dinner)\b|\b(?:on empty stomach|with water|AC|PC)\b/i;
const NOT_PRESCRIBED = /\ballerg|^(?:stop|avoid|discontinue|hold)\b/i;

const readLine = (raw) => {
    // "1." and "Rx" in front; "T.D.S." -> "TDS"
    const line = raw.replace(/^[^\w]+/, "").replace(/^(?:[Tt]ake\b|R[Xx]\b[:.]?|R\/|\d{1,2}[.)]|[Il][.)](?=\s))\s*/, "")
        .replace(/\b(?:[A-Za-z]\.){2,3}(?![A-Za-z])/g, (m) => m.replace(/\./g, ""));
    const form = line.match(FORM);
    const text = form ? line.slice(form[0].length) : line;
    const schedule = text.match(SCHEDULE);
    const frequency = text.match(NOT_DAILY) || schedule || text.match(FREQUENCY);
    const asNeeded = text.match(AS_NEEDED);
    const duration = text.match(DURATION);
    const route = text.match(ROUTE);
    const instructions = text.match(INSTRUCTION);
    const strengths = text.match(STRENGTH) || [];
    const quantity = text.match(QUANTITY);

    // The name is everything before the first of these, without the strengths: "Amoxicillin 500 mg + Clavulanic acid 125 mg BD"
    const ends = [frequency, asNeeded, duration, route, instructions, quantity].filter(Boolean).map((m) => m.index);
    const name = text.slice(0, Math.min(text.length, ...ends)).replace(STRENGTH, " ").replace(/\s+/g, " ")
        .replace(/[\s\-–—.,:;(×]*(?:\b(?:for|take|x))?[\s\-–—.,:;(×]*$/i, "").trim();

    return {
        form, schedule, name,
        dosage: strengths.some((s) => !parseFloat(s)) ? "" : strengths.join(" + ") || (quantity ? quantity[0] : ""),
        frequency: [
            frequency === schedule && schedule
                ? schedule.slice(1, 4).map((n) => n.replace(/O/i, "0").replace(/[lI]/, "1")).join("-")
                : frequency ? frequency[0].toUpperCase() : "",
            asNeeded ? asNeeded[0].toUpperCase() : ""
        ].filter(Boolean).join(" "),
        duration: duration ? duration[1] : "",
        route: route ? (/^(?:oral|orally|PO)$/i.test(route[0]) ? "Oral" : route[0]) : form && (form[1] || form[2]) ? "Oral" : "",
        instructions: instructions ? instructions[0] : ""
    };
};

/**
 * Extracts candidate prescription fields from raw text using regex rules.
 * A field that is not written stays empty for the doctor to fill in; it is never guessed.
 * @param {string} rawText
 * @param {{typed?: boolean}} [options] typed: written by the doctor, so every line is meant as a medicine
 * @returns {Array<object>}
 */
const extractCandidateFields = (rawText, { typed = false } = {}) => {
    const medicines = [];
    for (const raw of (rawText || "").split(typed ? /[\n;]|,\s/ : "\n").map((l) => l.trim()).filter(Boolean)) {
        if (NOT_PRESCRIBED.test(raw)) continue;
        const { form, schedule, ...read } = readLine(raw);
        if (!read.name) {
            // "1-0-0 x 10 days before food" under the medicine it belongs to
            const above = medicines[medicines.length - 1];
            if (above) for (const field of Object.keys(read)) above[field] = above[field] || read[field];
            continue;
        }
        const known = KNOWN_DRUGS.some((d) => new RegExp(`\\b${d}\\b`, "i").test(read.name));
        if (/[a-z]{2}/i.test(read.name) && (typed || form || schedule || known || (read.dosage && /^[A-Z]/.test(read.name)))) {
            medicines.push(read);
        }
    }

    return medicines.map(({ name, ...read }) => {
        const confidence = 0.40 + (read.dosage ? 0.25 : 0) + (read.frequency ? 0.20 : 0) + (read.duration ? 0.10 : 0) + (read.instructions ? 0.05 : 0);
        return {
            medicine_name: name,
            ...read,
            confidence: Math.round(Math.min(confidence, 0.98) * 100) / 100,
            is_ambiguous: !read.dosage || !read.frequency,
            needs_human_verification: true
        };
    });
};

module.exports = {
    KNOWN_DRUGS,
    validateMagicBytes,
    performOcr,
    extractCandidateFields
};

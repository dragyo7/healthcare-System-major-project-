const fs = require('fs');
const path = require('path');
const file = path.resolve(__dirname, '../frontend/src/constants/translations.js');
let content = fs.readFileSync(file, 'utf8');

const newKeys = {
  'Prescription OCR': {
    en: 'Prescription OCR',
    hi: 'प्रिस्क्रिप्शन ओसीआर',
    mr: 'प्रिस्क्रिप्शन ओसीआर',
    gu: 'પ્રિસ્ક્રિપ્શન ઓસીઆર'
  },
  'Physical Prescription OCR & Review Workflow': {
    en: 'Physical Prescription OCR & Review Workflow',
    hi: 'शारीरिक पर्ची ओसीआर और समीक्षा कार्यप्रवाह',
    mr: 'भौतिक प्रिस्क्रिप्शन ओसीआर आणि पुनरावलोकन कार्यप्रवाह',
    gu: 'શારીરિક પ્રિસ્ક્રિપ્શન ઓસીઆર અને સમીક્ષા કાર્યપ્રવાહ'
  },
  'Upload scanned or photographed paper prescriptions. Tesseract.js extracts medicines offline, enforcing clinician review before persistence.': {
    en: 'Upload scanned or photographed paper prescriptions. Tesseract.js extracts medicines offline, enforcing clinician review before persistence.',
    hi: 'स्कैन या फोटो ली गई पर्चियां अपलोड करें। Tesseract.js दवाओं को ऑफलाइन निकालता है, सहेजने से पहले चिकित्सक समीक्षा लागू करता है।',
    mr: 'स्कॅन किंवा फोटो काढलेले प्रिस्क्रिप्शन अपलोड करा. Tesseract.js औषधे ऑफलाइन काढते, जतन करण्यापूर्वी वैद्यकीय पुनरावलोकन लागू करते.',
    gu: 'સ્કેન કરેલ અથવા ફોટો પાડેલ પ્રિસ્ક્રિપ્શન અપલોડ કરો. Tesseract.js દવાઓ ઑફલાઇન કાઢે છે, સાચવતા પહેલા તબીબી સમીક્ષા લાગુ કરે છે.'
  },
  'Select Prescription Image': {
    en: 'Select Prescription Image',
    hi: 'पर्ची की छवि चुनें',
    mr: 'प्रिस्क्रिप्शन प्रतिमा निवडा',
    gu: 'પ્રિસ્ક્રિપ્શન છબી પસંદ કરો'
  },
  'PNG, JPG, or WEBP (Max 5MB)': {
    en: 'PNG, JPG, or WEBP (Max 5MB)',
    hi: 'PNG, JPG, या WEBP (अधिकतम 5MB)',
    mr: 'PNG, JPG, किंवा WEBP (कमाल 5MB)',
    gu: 'PNG, JPG, અથવા WEBP (મહત્તમ 5MB)'
  },
  'Process Prescription with OCR': {
    en: 'Process Prescription with OCR',
    hi: 'ओसीआर के साथ पर्ची संसाधित करें',
    mr: 'ओसीआर सह प्रिस्क्रिप्शन प्रक्रिया करा',
    gu: 'ઓસીઆર સાથે પ્રિસ્ક્રિપ્શન પ્રોસેસ કરો'
  },
  'Running Local OCR Pipeline...': {
    en: 'Running Local OCR Pipeline...',
    hi: 'स्थानीय ओसीआर पाइपलाइन चल रही है...',
    mr: 'स्थानिक ओसीआर पाइपलाइन चालू आहे...',
    gu: 'સ્થાનિક ઓસીઆર પાઇપલાઇન ચાલી રહી છે...'
  },
  'Raw Extracted Text': {
    en: 'Raw Extracted Text',
    hi: 'मूल निकाला गया पाठ',
    mr: 'मूळ काढलेला मजकूर',
    gu: 'મૂળ કાઢેલ ટેક્સ્ટ'
  },
  'Extracted Medications (Clinician Review)': {
    en: 'Extracted Medications (Clinician Review)',
    hi: 'निकाली गई दवाएं (चिकित्सक समीक्षा)',
    mr: 'काढलेली औषधे (वैद्यकीय पुनरावलोकन)',
    gu: 'કાઢેલી દવાઓ (તબીબી સમીક્ષા)'
  },
  'Clinician Verification Required: Verify and edit extracted drug names, dosages, and frequencies before signing.': {
    en: 'Clinician Verification Required: Verify and edit extracted drug names, dosages, and frequencies before signing.',
    hi: 'चिकित्सक सत्यापन आवश्यक: हस्ताक्षर करने से पहले निकाली गई दवाओं के नाम, खुराक और आवृत्ति की पुष्टि और संपादन करें।',
    mr: 'वैद्यकीय पडताळणी आवश्यक: स्वाक्षरी करण्यापूर्वी काढलेली औषधांची नावे, डोस आणि वारंवारतेची पडताळणी व संपादन करा.',
    gu: 'તબીબી ચકાસણી જરૂરી: સહી કરતા પહેલા કાઢેલી દવાઓના નામ, ડોઝ અને આવર્તન ચકાસો અને સંપાદિત કરો.'
  },
  'Confirm & Sign Prescription': {
    en: 'Confirm & Sign Prescription',
    hi: 'पर्ची की पुष्टि करें और हस्ताक्षर करें',
    mr: 'प्रिस्क्रिप्शनची पुष्टी करा आणि स्वाक्षरी करा',
    gu: 'પ્રિસ્ક્રિપ્શનની પુષ્ટિ કરો અને સહી કરો'
  },
  'Discard OCR': {
    en: 'Discard OCR',
    hi: 'ओसीआर रद्द करें',
    mr: 'ओसीआर रद्द करा',
    gu: 'ઓસીઆર રદ કરો'
  },
  'Awaiting Clinician Confirmation': {
    en: 'Awaiting Clinician Confirmation',
    hi: 'चिकित्सक पुष्टि की प्रतीक्षा है',
    mr: 'वैद्यकीय पुष्टीकरणाची प्रतीक्षा आहे',
    gu: 'તબીબી પુષ્ટિની રાહ જોઈ રહ્યું છે'
  },
  'Add Medication': {
    en: 'Add Medication',
    hi: 'दवा जोड़ें',
    mr: 'औषध जोडा',
    gu: 'દવા ઉમેરો'
  },
  'File exceeds maximum size limit of 5MB': {
    en: 'File exceeds maximum size limit of 5MB',
    hi: 'फ़ाइल 5MB की अधिकतम आकार सीमा से अधिक है',
    mr: 'फाइल 5MB च्या कमाल आकार मर्यादेपेक्षा जास्त आहे',
    gu: 'ફાઇલ 5MB ની મહત્તમ કદ મર્યાદા કરતાં વધી ગઈ છે'
  },
  'Invalid file type. Please upload a PNG, JPEG, or WEBP image.': {
    en: 'Invalid file type. Please upload a PNG, JPEG, or WEBP image.',
    hi: 'अमान्य फ़ाइल प्रकार। कृपया PNG, JPEG, या WEBP छवि अपलोड करें।',
    mr: 'अवैध फाइल प्रकार. कृपया PNG, JPEG, किंवा WEBP प्रतिमा अपलोड करा.',
    gu: 'અમાન્ય ફાઇલ પ્રકાર. કૃપા કરીને PNG, JPEG, અથવા WEBP છબી અપલોડ કરો.'
  },
  'Please select an image file to upload.': {
    en: 'Please select an image file to upload.',
    hi: 'कृपया अपलोड करने के लिए एक छवि फ़ाइल चुनें।',
    mr: 'कृपया अपलोड करण्यासाठी एक प्रतिमा फाइल निवडा.',
    gu: 'કૃપા કરીને અપલોડ કરવા માટે એક ઇમેજ ફાઇલ પસંદ કરો.'
  },
  'Please select a patient before processing OCR prescription.': {
    en: 'Please select a patient before processing OCR prescription.',
    hi: 'कृपया ओसीआर पर्ची संसाधित करने से पहले एक मरीज का चयन करें।',
    mr: 'कृपया ओसीआर प्रिस्क्रिप्शन प्रक्रिया करण्यापूर्वी रुग्ण निवडा.',
    gu: 'કૃપા કરીને ઓસીઆર પ્રિસ્ક્રિપ્શન પ્રોસેસ કરતા પહેલા દર્દી પસંદ કરો.'
  },
  'OCR processing failed.': {
    en: 'OCR processing failed.',
    hi: 'ओसीआर प्रसंस्करण विफल रहा।',
    mr: 'ओसीआर प्रक्रिया अयशस्वी झाली.',
    gu: 'ઓસીઆર પ્રોસેસિંગ નિષ્ફળ ગયું.'
  },
  'OCR Prescription successfully confirmed and persisted': {
    en: 'OCR Prescription successfully confirmed and persisted',
    hi: 'ओसीआर पर्ची सफलतापूर्वक पुष्ट और सहेजी गई',
    mr: 'ओसीआर प्रिस्क्रिप्शन यशस्वीरित्या पुष्टी आणि जतन केले',
    gu: 'ઓસીઆર પ્રિસ્ક્રિપ્શન સફળતાપૂર્વક પુષ્ટિ અને સાચવવામાં આવ્યું'
  }
};

let insertText = '';
for (const [key, trans] of Object.entries(newKeys)) {
  insertText += `  ${JSON.stringify(key)}: ${JSON.stringify(trans, null, 4).replace(/\\n/g, '\n  ')},\n`;
}

// Insert right before the closing brace of translations object
const lastBraceIdx = content.lastIndexOf('};');
if (lastBraceIdx !== -1) {
  content = content.slice(0, lastBraceIdx) + insertText + content.slice(lastBraceIdx);
  fs.writeFileSync(file, content, 'utf8');
  console.log('Successfully added ' + Object.keys(newKeys).length + ' OCR translation keys!');
} else {
  console.error('Could not find closing brace');
}

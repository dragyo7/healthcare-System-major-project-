import fs from "fs";
import path from "path";
import { fileURLToPath, pathToFileURL } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const translationsPath = path.join(__dirname, "../frontend/src/constants/translations.js");
const translationsUrl = pathToFileURL(translationsPath).href;

const additionalDictionary = {
  // Directory & Lists
  "Patient Directory & Clinical Dossiers": {
    hi: "मरीज निर्देशिका और नैदानिक फाइलें",
    mr: "रुग्ण निर्देशिका आणि क्लिनिकल डॉसियर्स",
    gu: "દર્દી ડિરેક્ટરી અને ક્લિનિકલ ડોઝિયર્સ"
  },
  "Search authorized patient records to inspect symptoms, diagnoses, prescriptions, and launch CDS.": {
    hi: "लक्षणों, निदान, नुस्खे का निरीक्षण करने और सीडीएस लॉन्च करने के लिए अधिकृत मरीज रिकॉर्ड खोजें।",
    mr: "लक्षणे, निदान, प्रिस्क्रिप्शन तपासण्यासाठी आणि सीडीएस सुरू करण्यासाठी अधिकृत रुग्ण नोंदी शोधा.",
    gu: "લક્ષણો, નિદાન, પ્રિસ્ક્રિપ્શન્સનું નિરીક્ષણ કરવા અને સીડીએસ શરૂ કરવા માટે અધિકૃત દર્દીના રેકોર્ડ શોધો."
  },
  "Search by name, email, or phone...": {
    hi: "नाम, ईमेल या फोन द्वारा खोजें...",
    mr: "नाव, ईमेल किंवा फोनद्वारे शोधा...",
    gu: "નામ, ઇમેઇલ અથવા ફોન દ્વારા શોધો..."
  },
  "Patient Name": {
    hi: "मरीज का नाम",
    mr: "रुग्णाचे नाव",
    gu: "દર્દીનું નામ"
  },
  "Contact": {
    hi: "संपर्क",
    mr: "संपर्क",
    gu: "સંપર્ક"
  },
  "Demographics": {
    hi: "जनसांख्यिकी",
    mr: "जनसांख्यिकी",
    gu: "વસ્તીવિષયક"
  },
  "Registration Date": {
    hi: "पंजीकरण तिथि",
    mr: "नोंदणी तारीख",
    gu: "નોંધણી તારીખ"
  },
  "Actions": {
    hi: "कार्रवाई",
    mr: "कृती",
    gu: "ક્રિયાઓ"
  },
  "View Dossier": {
    hi: "फ़ाइल देखें",
    mr: "डॉसियर पहा",
    gu: "ડોઝિયર જુઓ"
  },
  "Launch CDS Assistant": {
    hi: "सीडीएस सहायक शुरू करें",
    mr: "सीडीएस सहाय्यक सुरू करा",
    gu: "સીડીએસ સહાયક શરૂ કરો"
  },
  "New Prescription": {
    hi: "नया नुस्खा",
    mr: "नवीन प्रिस्क्रिप्शन",
    gu: "નવું પ્રિસ્ક્રિપ્શન"
  },
  "Discharge Summary": {
    hi: "डिस्चार्ज सारांश",
    mr: "डिस्चार्ज सारांश",
    gu: "ડિસ્ચાર્જ સારાંશ"
  },
  "Patient Demographics": {
    hi: "मरीज जनसांख्यिकी",
    mr: "रुग्ण जनसांख्यिकी",
    gu: "દર્દી વસ્તીવિષયક"
  },
  "Phone": {
    hi: "फ़ोन",
    mr: "फोन",
    gu: "ફોન"
  },
  "Email": {
    hi: "ईमेल",
    mr: "ईमेल",
    gu: "ઇમેઇલ"
  },
  "Address": {
    hi: "पता",
    mr: "पत्ता",
    gu: "સરનામું"
  },
  "Recorded Symptoms": {
    hi: "दर्ज किए गए लक्षण",
    mr: "नोंदवलेली लक्षणे",
    gu: "નોંધાયેલા લક્ષણો"
  },
  "Allergies & Contraindications": {
    hi: "एलर्जी और मतभेद",
    mr: "अ‍ॅलर्जी आणि विरोधाभास",
    gu: "એલર્જી અને વિરોધાભાસ"
  },
  "Verified Prescriptions & Active Regimens": {
    hi: "सत्यापित नुस्खे और सक्रिय उपचार",
    mr: "सत्यापित प्रिस्क्रिप्शन आणि सक्रिय उपचार",
    gu: "ચકાસાયેલ પ્રિસ્ક્રિપ્શન્સ અને સક્રિય ઉપચાર"
  },
  "Post-Discharge Care Guidelines": {
    hi: "डिस्चार्ज पश्चात देखभाल दिशानिर्देश",
    mr: "डिस्चार्ज पश्चात काळजी मार्गदर्शक तत्त्वे",
    gu: "ડિસ્ચાર્જ પછીની સંભાળ માર્ગદર્શિકા"
  },
  "Medicine": {
    hi: "दवा",
    mr: "औषध",
    gu: "દવા"
  },
  "Dosage": {
    hi: "खुराक",
    mr: "मात्रा",
    gu: "ડોઝ"
  },
  "Frequency": {
    hi: "आवृत्ति",
    mr: "वारंवारता",
    gu: "આવર્તન"
  },
  "Duration": {
    hi: "अवधि",
    mr: "कालावधी",
    gu: "સમયગાળો"
  },
  "Instructions": {
    hi: "निर्देश",
    mr: "सूचना",
    gu: "સૂચનાઓ"
  },
  "Edit Discharge Summary": {
    hi: "डिस्चार्ज सारांश संपादित करें",
    mr: "डिस्चार्ज सारांश संपादित करा",
    gu: "ડિસ્ચાર્જ સારાંશ સંપાદિત કરો"
  },
  "+ Create Discharge": {
    hi: "+ डिस्चार्ज बनाएं",
    mr: "+ डिस्चार्ज तयार करा",
    gu: "+ ડિસ્ચાર્જ બનાવો"
  },
  "No active symptoms on file.": {
    hi: "फ़ाइल पर कोई सक्रिय लक्षण नहीं है।",
    mr: "नोंदीवर कोणतीही सक्रिय लक्षणे नाहीत.",
    gu: "ફાઇલ પર કોઈ સક્રિય લક્ષણો નથી."
  },
  "No known contraindications recorded.": {
    hi: "कोई ज्ञात एलर्जी या मतभेद दर्ज नहीं है।",
    mr: "कोणतीही ज्ञात अ‍ॅलर्जी नोंदवलेली नाही.",
    gu: "કોઈ જાણીતી એલર્જી નોંધાયેલ નથી."
  },
  "No previous prescriptions recorded for this patient.": {
    hi: "इस मरीज के लिए कोई पिछला नुस्खा दर्ज नहीं है।",
    mr: "या रुग्णासाठी कोणतेही मागील प्रिस्क्रिप्शन नोंदवलेले नाही.",
    gu: "આ દર્દી માટે કોઈ અગાઉનું પ્રિસ્ક્રિપ્શન નોંધાયેલ નથી."
  },
  "No post-discharge care record has been generated for this patient yet.": {
    hi: "इस मरीज के लिए अभी तक कोई डिस्चार्ज पश्चात देखभाल रिकॉर्ड नहीं बनाया गया है।",
    mr: "या रुग्णासाठी अद्याप कोणताही डिस्चार्ज पश्चात काळजी रेकॉर्ड तयार केलेला नाही.",
    gu: "આ દર્દી માટે હજી સુધી કોઈ ડિસ્ચાર્જ પછીનો રેકોર્ડ બનાવવામાં આવ્યો નથી."
  },

  // Discharge Care
  "Post-Discharge Follow-Up Care Studio": {
    hi: "डिस्चार्ज पश्चात अनुवर्ती देखभाल स्टूडियो",
    mr: "डिस्चार्ज पश्चात पाठपुरावा काळजी स्टुडिओ",
    gu: "ડિસ્ચાર્જ પછી ફોલો-અપ કેર સ્ટુડિયો"
  },
  "Select Patient": {
    hi: "मरीज चुनें",
    mr: "रुग्ण निवडा",
    gu: "દર્દી પસંદ કરો"
  },
  "Dietary & Lifestyle Guidelines": {
    hi: "आहार और जीवनशैली दिशानिर्देश",
    mr: "आहार आणि जीवनशैली मार्गदर्शक तत्त्वे",
    gu: "આહાર અને જીવનશૈલી માર્ગદર્શિકા"
  },
  "Condition at Discharge": {
    hi: "डिस्चार्ज के समय स्थिति",
    mr: "डिस्चार्जच्या वेळी स्थिती",
    gu: "ડિસ્ચાર્જ વખતે સ્થિતિ"
  },
  "Stable": {
    hi: "स्थिर",
    mr: "स्थिर",
    gu: "સ્થિર"
  },
  "Critical": {
    hi: "गंभीर",
    mr: "गंभीर",
    gu: "ગંભીર"
  },
  "Discharge Summary saved and issued successfully!": {
    hi: "डिस्चार्ज सारांश सफलतापूर्वक सहेजा और जारी किया गया!",
    mr: "डिस्चार्ज सारांश यशस्वीरित्या जतन केला आणि जारी केला!",
    gu: "ડિસ્ચાર્જ સારાંશ સફળતાપૂર્વક સાચવવામાં આવ્યો અને જારી કરવામાં આવ્યો!"
  },

  // Patient Portal
  "My Prescriptions & Regimens": {
    hi: "मेरे नुस्खे और औषधियां",
    mr: "माझी औषधे आणि उपचार",
    gu: "મારા પ્રિસ્ક્રિપ્શન્સ અને દવાઓ"
  },
  "Prescription Details": {
    hi: "नुस्खे का विवरण",
    mr: "प्रिस्क्रिप्शन तपशील",
    gu: "પ્રિસ્ક્રિપ્શન વિગતો"
  },
  "Medication Name": {
    hi: "दवा का नाम",
    mr: "औषधाचे नाव",
    gu: "દવાનું નામ"
  },
  "Strength / Dosage": {
    hi: "मात्रा / खुराक",
    mr: "सामर्थ्य / मात्रा",
    gu: "શક્તિ / ડોઝ"
  },
  "Routine / Timing": {
    hi: "दिनचर्या / समय",
    mr: "दिनचर्या / वेळ",
    gu: "દિનચર્યા / સમય"
  },
  "Special Instructions": {
    hi: "विशेष निर्देश",
    mr: "विशेष सूचना",
    gu: "વિશેષ સૂચનાઓ"
  },
  "Medical History & Clinical Profile": {
    hi: "चिकित्सा इतिहास और नैदानिक प्रोफ़ाइल",
    mr: "वैद्यकीय इतिहास आणि क्लिनिकल प्रोफाइल",
    gu: "તબીબી ઇતિહાસ અને ક્લિનિકલ પ્રોફાઇલ"
  },
  "Authoritative health conditions, reported symptoms, and diagnostic laboratory records.": {
    hi: "प्रामाणिक स्वास्थ्य स्थितियां, रिपोर्ट किए गए लक्षण और नैदानिक प्रयोगशाला रिकॉर्ड।",
    mr: "अधिकृत आरोग्य स्थिती, नोंदवलेली लक्षणे आणि प्रयोगशाळा नोंदी.",
    gu: "અધિકૃત આરોગ્ય સ્થિતિઓ, નોંધાયેલા લક્ષણો અને પ્રયોગશાળાના રેકોર્ડ્સ."
  },
  "Patient Health Profile & Demographics": {
    hi: "मरीज स्वास्थ्य प्रोफ़ाइल और विवरण",
    mr: "रुग्ण आरोग्य प्रोफाइल आणि जनसांख्यिकी",
    gu: "દર્દી આરોગ્ય પ્રોફાઇલ અને વસ્તીવિષયક"
  },
  "Verified identity, clinical emergency contacts, and recorded physiological indicators.": {
    hi: "सत्यापित पहचान, नैदानिक आपातकालीन संपर्क और शारीरिक संकेतक।",
    mr: "सत्यापित ओळख, आणीबाणी संपर्क आणि शारीरिक निर्देशक.",
    gu: "ચકાસાયેલ ઓળખ, કટોકટી સંપર્કો અને શારીરિક સૂચકાંકો."
  },
  "Full Name": {
    hi: "पूरा नाम",
    mr: "पूर्ण नाव",
    gu: "પૂરું નામ"
  },
  "Gender": {
    hi: "लिंग",
    mr: "लिंग",
    gu: "જાતિ"
  },
  "Male": {
    hi: "पुरुष",
    mr: "पुरुष",
    gu: "પુરુષ"
  },
  "Female": {
    hi: "महिला",
    mr: "स्त्री",
    gu: "સ્ત્રી"
  },
  "Date of Birth": {
    hi: "जन्म तिथि",
    mr: "जन्मतारीख",
    gu: "જન્મ તારીખ"
  },
  "Emergency Contact Phone": {
    hi: "आपातकालीन संपर्क फोन",
    mr: "आणीबाणी संपर्क फोन",
    gu: "કટોકટી સંપર્ક ફોન"
  },
  "Clinical Emergency Protocol": {
    hi: "नैदानिक आपातकालीन प्रोटोकॉल",
    mr: "क्लिनिकल आणीबाणी प्रोटोकॉल",
    gu: "ક્લિનિકલ કટોકટી પ્રોટોકોલ"
  },
  "National Medical Toll-Free Emergency": {
    hi: "राष्ट्रीय चिकित्सा टोल-फ्री आपातकाल",
    mr: "राष्ट्रीय वैद्यकीय टोल-फ्री आणीबाणी",
    gu: "રાષ્ટ્રીય તબીબી ટોલ-ફ્રી કટોકટી"
  },
  "Call 108 / 112 for immediate emergency response": {
    hi: "तत्काल आपातकालीन प्रतिक्रिया के लिए 108 / 112 पर कॉल करें",
    mr: "तातडीच्या आणीबाणीसाठी 108 / 112 वर कॉल करा",
    gu: "તાત્કાલિક કટોકટી પ્રતિસાદ માટે 108 / 112 પર કૉલ કરો"
  },

  // Receptionist
  "Patient Intake & Registry": {
    hi: "मरीज प्रवेश और रजिस्ट्री",
    mr: "रुग्ण नोंदणी आणि रजिस्ट्री",
    gu: "દર્દી પ્રવેશ અને રજિસ્ટ્રી"
  },
  "Manage patient registrations, issue cryptographic activation links, and coordinate front-desk admissions.": {
    hi: "मरीज पंजीकरण प्रबंधित करें, सक्रियण लिंक जारी करें और प्रवेश का समन्वय करें।",
    mr: "रुग्ण नोंदणी व्यवस्थापित करा, अ‍ॅक्टिव्हेशन लिंक्स जारी करा आणि समन्वयन करा.",
    gu: "દર્દીની નોંધણીઓ મેનેજ કરો, સક્રિયકરણ લિંક્સ જારી કરો અને પ્રવેશનું સંકલન કરો."
  },
  "+ Register Intake Patient": {
    hi: "+ नए मरीज का प्रवेश करें",
    mr: "+ नवीन रुग्णाची नोंदणी करा",
    gu: "+ નવા દર્દીનો પ્રવેશ કરો"
  },
  "Registered Patients": {
    hi: "पंजीकृत मरीज",
    mr: "नोंदणीकृत रुग्ण",
    gu: "નોંધાયેલા દર્દીઓ"
  },
  "Issue Activation Link": {
    hi: "सक्रियण लिंक जारी करें",
    mr: "अ‍ॅक्टिव्हेशन लिंक जारी करा",
    gu: "સક્રિયકરણ લિંક જારી કરો"
  },
  "Activation Link Ready": {
    hi: "सक्रियण लिंक तैयार है",
    mr: "अ‍ॅक्टिव्हेशन लिंक तयार आहे",
    gu: "સક્રિયકરણ લિંક તૈયાર છે"
  },
  "Close": {
    hi: "बंद करें",
    mr: "बंद करा",
    gu: "બંધ કરો"
  },

  // Prescription OCR Workflow
  "Physical Prescription OCR & Review Workflow": {
    hi: "शारीरिक पर्ची ओसीआर और समीक्षा कार्यप्रवाह",
    mr: "भौतिक प्रिस्क्रिप्शन ओसीआर आणि पुनरावलोकन कार्यप्रवाह",
    gu: "શારીરિક પ્રિસ્ક્રિપ્શન ઓસીઆર અને સમીક્ષા કાર્યપ્રવાહ"
  },
  "Upload scanned or photographed paper prescriptions. Tesseract.js extracts medicines offline, enforcing clinician review before persistence.": {
    hi: "स्कैन या फोटो ली गई पर्चियां अपलोड करें। Tesseract.js दवाओं को ऑफलाइन निकालता है, सहेजने से पहले चिकित्सक समीक्षा लागू करता है।",
    mr: "स्कॅन किंवा फोटो काढलेले प्रिस्क्रिप्शन अपलोड करा. Tesseract.js औषधे ऑफलाइन काढते, जतन करण्यापूर्वी वैद्यकीय पुनरावलोकन लागू करते.",
    gu: "સ્કેન કરેલ અથવા ફોટો પાડેલ પ્રિસ્ક્રિપ્શન અપલોડ કરો. Tesseract.js દવાઓ ઑફલાઇન કાઢે છે, સાચવતા પહેલા તબીબી સમીક્ષા લાગુ કરે છે."
  },
  "Select Prescription Image": {
    hi: "पर्ची की छवि चुनें",
    mr: "प्रिस्क्रिप्शन प्रतिमा निवडा",
    gu: "પ્રિસ્ક્રિપ્શન છબી પસંદ કરો"
  },
  "PNG, JPG, or WEBP (Max 5MB)": {
    hi: "PNG, JPG, या WEBP (अधिकतम 5MB)",
    mr: "PNG, JPG, किंवा WEBP (कमाल 5MB)",
    gu: "PNG, JPG, અથવા WEBP (મહત્તમ 5MB)"
  },
  "Process Prescription with OCR": {
    hi: "ओसीआर के साथ पर्ची संसाधित करें",
    mr: "ओसीआर सह प्रिस्क्रिप्शन प्रक्रिया करा",
    gu: "ઓસીઆર સાથે પ્રિસ્ક્રિપ્શન પ્રોસેસ કરો"
  },
  "Running Local OCR Pipeline...": {
    hi: "स्थानीय ओसीआर पाइपलाइन चल रही है...",
    mr: "स्थानिक ओसीआर पाइपलाइन चालू आहे...",
    gu: "સ્થાનિક ઓસીઆર પાઇપલાઇન ચાલી રહી છે..."
  },
  "Raw Extracted Text": {
    hi: "मूल निकाला गया पाठ",
    mr: "मूळ काढलेला मजकूर",
    gu: "મૂળ કાઢેલ ટેક્સ્ટ"
  },
  "Extracted Medications (Clinician Review)": {
    hi: "निकाली गई दवाएं (चिकित्सक समीक्षा)",
    mr: "काढलेली औषधे (वैद्यकीय पुनरावलोकन)",
    gu: "કાઢેલી દવાઓ (તબીબી સમીક્ષા)"
  },
  "Clinician Verification Required: Verify and edit extracted drug names, dosages, and frequencies before signing.": {
    hi: "चिकित्सक सत्यापन आवश्यक: हस्ताक्षर करने से पहले निकाली गई दवाओं के नाम, खुराक और आवृत्ति की पुष्टि और संपादन करें।",
    mr: "वैद्यकीय पडताळणी आवश्यक: स्वाक्षरी करण्यापूर्वी काढलेली औषधांची नावे, डोस आणि वारंवारतेची पडताळणी व संपादन करा.",
    gu: "તબીબી ચકાસણી જરૂરી: સહી કરતા પહેલા કાઢેલી દવાઓના નામ, ડોઝ અને આવર્તન ચકાસો અને સંપાદિત કરો."
  },
  "Confirm & Sign Prescription": {
    hi: "पर्ची की पुष्टि करें और हस्ताक्षर करें",
    mr: "प्रिस्क्रिप्शनची पुष्टी करा आणि स्वाक्षरी करा",
    gu: "પ્રિસ્ક્રિપ્શનની પુષ્ટિ કરો અને સહી કરો"
  },
  "Discard OCR": {
    hi: "ओसीआर रद्द करें",
    mr: "ओसीआर रद्द करा",
    gu: "ઓસીઆર રદ કરો"
  },
  "Awaiting Clinician Confirmation": {
    hi: "चिकित्सक पुष्टि की प्रतीक्षा है",
    mr: "वैद्यकीय पुष्टीकरणाची प्रतीक्षा आहे",
    gu: "તબીબી પુષ્ટિની રાહ જોઈ રહ્યું છે"
  },
  "Add Medication": {
    hi: "दवा जोड़ें",
    mr: "औषध जोडा",
    gu: "દવા ઉમેરો"
  },
  "File exceeds maximum size limit of 5MB": {
    hi: "फ़ाइल 5MB की अधिकतम आकार सीमा से अधिक है",
    mr: "फाइल 5MB च्या कमाल आकार मर्यादेपेक्षा जास्त आहे",
    gu: "ફાઇલ 5MB ની મહત્તમ કદ મર્યાદા કરતાં વધી ગઈ છે"
  },
  "Invalid file type. Please upload a PNG, JPEG, or WEBP image.": {
    hi: "अमान्य फ़ाइल प्रकार। कृपया PNG, JPEG, या WEBP छवि अपलोड करें।",
    mr: "अवैध फाइल प्रकार. कृपया PNG, JPEG, किंवा WEBP प्रतिमा अपलोड करा.",
    gu: "અમાન્ય ફાઇલ પ્રકાર. કૃપા કરીને PNG, JPEG, અથવા WEBP છબી અપલોડ કરો."
  },
  "Please select an image file to upload.": {
    hi: "कृपया अपलोड करने के लिए एक छवि फ़ाइल चुनें।",
    mr: "कृपया अपलोड करण्यासाठी एक प्रतिमा फाइल निवडा.",
    gu: "કૃપા કરીને અપલોડ કરવા માટે એક ઇમેજ ફાઇલ પસંદ કરો."
  },
  "Please select a patient before processing OCR prescription.": {
    hi: "कृपया ओसीआर पर्ची संसाधित करने से पहले एक मरीज का चयन करें।",
    mr: "कृपया ओसीआर प्रिस्क्रिप्शन प्रक्रिया करण्यापूर्वी रुग्ण निवडा.",
    gu: "કૃપા કરીને ઓસીઆર પ્રિસ્ક્રિપ્શન પ્રોસેસ કરતા પહેલા દર્દી પસંદ કરો."
  },
  "OCR processing failed.": {
    hi: "ओसीआर प्रसंस्करण विफल रहा।",
    mr: "ओसीआर प्रक्रिया अयशस्वी झाली.",
    gu: "ઓસીઆર પ્રોસેસિંગ નિષ્ફળ ગયું."
  },
  "OCR Prescription successfully confirmed and persisted": {
    hi: "ओसीआर पर्ची सफलतापूर्वक पुष्ट और सहेजी गई",
    mr: "ओसीआर प्रिस्क्रिप्शन यशस्वीरित्या पुष्टी आणि जतन केले",
    gu: "ઓસીઆર પ્રિસ્ક્રિપ્શન સફળતાપૂર્વક પુષ્ટિ અને સાચવવામાં આવ્યું"
  },
  "Selected Prescription Image": {
    hi: "चयनित पर्ची छवि",
    mr: "निवडलेली प्रिस्क्रिप्शन प्रतिमा",
    gu: "પસંદ કરેલ પ્રિસ્ક્રિપ્શન છબી"
  }
};

async function run() {
  const mod = await import(translationsUrl);
  const current = mod.UI_TRANSLATIONS;

  const languages = ["en", "hi", "mr", "gu"];

  for (const [key, trans] of Object.entries(additionalDictionary)) {
    current.en[key] = key;
    current.hi[key] = trans.hi;
    current.mr[key] = trans.mr;
    current.gu[key] = trans.gu;
  }

  const enKeys = Object.keys(current.en);
  for (const lang of languages) {
    const missing = enKeys.filter(k => !current[lang][k]);
    if (missing.length > 0) {
      console.error(`Language ${lang} is missing ${missing.length} keys:`, missing);
      process.exit(1);
    }
  }

  console.log(`Verified translation parity across en, hi, mr, gu: ${enKeys.length} total keys.`);

  const out = `/**
 * Multilingual UI translations for English, Hindi, Marathi, and Gujarati.
 * Covers navigation, workspaces, forms, buttons, tables, dialogs, validation,
 * operational statuses, and clinical safety warnings while preserving
 * standard pharmacological terminology and medicine brand/generic names.
 */
export const UI_TRANSLATIONS = ${JSON.stringify(current, null, 2)};
`;

  fs.writeFileSync(translationsPath, out, "utf8");
  console.log("Successfully wrote updated translations to:", translationsPath);
}

run().catch(console.error);

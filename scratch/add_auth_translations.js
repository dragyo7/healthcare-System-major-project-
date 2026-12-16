const fs = require('fs');
const path = require('path');

const filePath = path.join(__dirname, '../frontend/src/constants/translations.js');
let content = fs.readFileSync(filePath, 'utf8');

const newKeys = {
  en: {
    "Sign In": "Sign In",
    "Create Account": "Create Account",
    "Select Your Clinical Role": "Select Your Clinical Role",
    "Doctor": "Doctor",
    "Patient": "Patient",
    "Reception": "Reception",
    "Access your appointments, prescriptions, and health records.": "Access your appointments, prescriptions, and health records.",
    "Clinician portal for consultations, prescriptions & CDS.": "Clinician portal for consultations, prescriptions & CDS.",
    "Administrative desk for intake, appointments & doctor registration.": "Administrative desk for intake, appointments & doctor registration.",
    "Email Address": "Email Address",
    "Password": "Password",
    "Authenticating with Clinical Gateway...": "Authenticating with Clinical Gateway...",
    "Sign In as Doctor": "Sign In as Doctor",
    "Sign In as Patient": "Sign In as Patient",
    "Sign In as Receptionist": "Sign In as Receptionist",
    "Quick Synthetic Demo Accounts": "Quick Synthetic Demo Accounts",
    "Don't have a patient account?": "Don't have a patient account?",
    "Received an activation link from reception?": "Received an activation link from reception?",
    "Activate Account": "Activate Account",
    "Server-Side RBAC • Express Gateway Port 5000": "Server-Side RBAC • Express Gateway Port 5000",
    "About & Clinical Ethics": "About & Clinical Ethics",
    "Clinical Decision Support": "Clinical Decision Support",
    "Modular Healthcare Platform • Evidence-Grounded Medical Intelligence": "Modular Healthcare Platform • Evidence-Grounded Medical Intelligence"
  },
  hi: {
    "Sign In": "साइन इन",
    "Create Account": "खाता बनाएं",
    "Select Your Clinical Role": "अपनी नैदानिक ​​भूमिका चुनें",
    "Doctor": "डॉक्टर",
    "Patient": "रोगी",
    "Reception": "रिसेप्शन",
    "Access your appointments, prescriptions, and health records.": "अपनी नियुक्तियों, नुस्खों और स्वास्थ्य रिकॉर्ड तक पहुंचें।",
    "Clinician portal for consultations, prescriptions & CDS.": "परामर्श, नुस्खे और सीडीएस के लिए चिकित्सक पोर्टल।",
    "Administrative desk for intake, appointments & doctor registration.": "इनटेक, नियुक्तियों और डॉक्टर पंजीकरण के लिए प्रशासनिक डेस्क।",
    "Email Address": "ईमेल पता",
    "Password": "पासवर्ड",
    "Authenticating with Clinical Gateway...": "क्लिनिकल गेटवे के साथ प्रमाणीकरण...",
    "Sign In as Doctor": "डॉक्टर के रूप में साइन इन करें",
    "Sign In as Patient": "रोगी के रूप में साइन इन करें",
    "Sign In as Receptionist": "रिसेप्शनिस्ट के रूप में साइन इन करें",
    "Quick Synthetic Demo Accounts": "त्वरित सिंथेटिक डेमो खाते",
    "Don't have a patient account?": "क्या आपके पास रोगी खाता नहीं है?",
    "Received an activation link from reception?": "रिसेप्शन से सक्रियण लिंक प्राप्त हुआ?",
    "Activate Account": "खाता सक्रिय करें",
    "Server-Side RBAC • Express Gateway Port 5000": "सर्वर-साइड आरबीएसी • एक्सप्रेस गेटवे पोर्ट 5000",
    "About & Clinical Ethics": "के बारे में एवं नैदानिक ​​आचार संहिता",
    "Clinical Decision Support": "क्लिनिकल निर्णय समर्थन",
    "Modular Healthcare Platform • Evidence-Grounded Medical Intelligence": "मॉड्यूलर हेल्थकेयर प्लेटफॉर्म • साक्ष्य-आधारित चिकित्सा बुद्धिमत्ता"
  },
  mr: {
    "Sign In": "साइन इन",
    "Create Account": "खाते तयार करा",
    "Select Your Clinical Role": "तुमची वैद्यकीय भूमिका निवडा",
    "Doctor": "डॉक्टर",
    "Patient": "रुग्ण",
    "Reception": "रिसेप्शन",
    "Access your appointments, prescriptions, and health records.": "तुमच्या भेटी, प्रिस्क्रिप्शन आणि आरोग्य नोंदी ॲक्सेस करा.",
    "Clinician portal for consultations, prescriptions & CDS.": "सल्लामसलत, प्रिस्क्रिप्शन आणि सीडीएससाठी डॉक्टर पोर्टल.",
    "Administrative desk for intake, appointments & doctor registration.": "नोंदणी, भेटी आणि डॉक्टर नोंदणीसाठी प्रशासकीय डेस्क.",
    "Email Address": "ईमेल पत्ता",
    "Password": "पासवर्ड",
    "Authenticating with Clinical Gateway...": "क्लिनिकल गेटवेशी प्रमाणीकरण...",
    "Sign In as Doctor": "डॉक्टर म्हणून साइन इन करा",
    "Sign In as Patient": "रुग्ण म्हणून साइन इन करा",
    "Sign In as Receptionist": "रिसेप्शनिस्ट म्हणून साइन इन करा",
    "Quick Synthetic Demo Accounts": "झटपट सिंथेटिक डेमो खाती",
    "Don't have a patient account?": "तुमच्याकडे रुग्ण खाते नाही का?",
    "Received an activation link from reception?": "रिसेप्शनकडून सक्रियकरण लिंक मिळाली?",
    "Activate Account": "खाते सक्रिय करा",
    "Server-Side RBAC • Express Gateway Port 5000": "सर्व्हर-साइड आरबीएसी • एक्सप्रेस गेटवे पोर्ट 5000",
    "About & Clinical Ethics": "माहिती आणि वैद्यकीय नैतिकता",
    "Clinical Decision Support": "क्लिनिकल निर्णय समर्थन",
    "Modular Healthcare Platform • Evidence-Grounded Medical Intelligence": "मॉड्यूलर हेल्थकेअर प्लॅटफॉर्म • पुरावा-आधारित वैद्यकीय बुद्धिमत्ता"
  },
  gu: {
    "Sign In": "સાઇન ઇન",
    "Create Account": "ખાતું બનાવો",
    "Select Your Clinical Role": "તમારી ક્લિનિકલ ભૂમિકા પસંદ કરો",
    "Doctor": "ડૉક્ટર",
    "Patient": "દર્દી",
    "Reception": "રિસેપ્શન",
    "Access your appointments, prescriptions, and health records.": "તમારી મુલાકાતો, પ્રિસ્ક્રિપ્શન્સ અને સ્વાસ્થ્ય રેકોર્ડ્સ ઍક્સેસ કરો.",
    "Clinician portal for consultations, prescriptions & CDS.": "પરામર્શ, પ્રિસ્ક્રિપ્શન્સ અને સીડીએસ માટે ક્લિનિશિયન પોર્ટલ.",
    "Administrative desk for intake, appointments & doctor registration.": "ઇન્ટેક, એપોઇન્ટમેન્ટ્સ અને ડૉક્ટર નોંધણી માટે વહીવટી ડેસ્ક.",
    "Email Address": "ઇમેઇલ સરનામું",
    "Password": "પાસવર્ડ",
    "Authenticating with Clinical Gateway...": "ક્લિનિકલ ગેટવે સાથે પ્રમાણીકરણ...",
    "Sign In as Doctor": "ડૉક્ટર તરીકે સાઇન ઇન કરો",
    "Sign In as Patient": "દર્દી તરીકે સાઇન ઇન કરો",
    "Sign In as Receptionist": "રિસેપ્શનિસ્ટ તરીકે સાઇન ઇન કરો",
    "Quick Synthetic Demo Accounts": "ઝડપી સિન્થેટીક ડેમો એકાઉન્ટ્સ",
    "Don't have a patient account?": "શું તમારી પાસે દર્દીનું ખાતું નથી?",
    "Received an activation link from reception?": "રિસેપ્શન તરફથી સક્રિયકરણ લિંક મળી?",
    "Activate Account": "ખાતું સક્રિય કરો",
    "Server-Side RBAC • Express Gateway Port 5000": "સર્વર-સાઇડ આરબીએસી • એક્સપ્રેસ ગેટવે પોર્ટ 5000",
    "About & Clinical Ethics": "વિશે અને ક્લિનિકલ નીતિશાસ્ત્ર",
    "Clinical Decision Support": "ક્લિનિકલ નિર્ણય સમર્થન",
    "Modular Healthcare Platform • Evidence-Grounded Medical Intelligence": "મોડ્યુલર હેલ્થકેર પ્લેટફોર્મ • પુરાવા-આધારિત તબીબી બુદ્ધિ"
  }
};

// Insert into each language before the closing brace of each language section
['en', 'hi', 'mr', 'gu'].forEach(lang => {
  const marker = `${lang}: {`;
  const nextMarker = lang === 'gu' ? '\n};' : `\n  ${lang === 'en' ? 'hi' : lang === 'hi' ? 'mr' : 'gu'}: {`;
  
  const startIndex = content.indexOf(marker);
  if (startIndex === -1) {
    console.error(`Marker ${marker} not found!`);
    return;
  }
  
  // Find the closing brace of this language block
  let closingBraceIndex = -1;
  if (lang === 'gu') {
    closingBraceIndex = content.lastIndexOf('  }');
  } else {
    const nextStart = content.indexOf(nextMarker, startIndex);
    closingBraceIndex = content.lastIndexOf('  },', nextStart);
  }
  
  const entriesStr = Object.entries(newKeys[lang])
    .map(([k, v]) => `    ${JSON.stringify(k)}: ${JSON.stringify(v)},`)
    .join('\n');
    
  content = content.slice(0, closingBraceIndex) + entriesStr + '\n' + content.slice(closingBraceIndex);
});

fs.writeFileSync(filePath, content, 'utf8');
console.log('Successfully added auth keys to all 4 languages!');

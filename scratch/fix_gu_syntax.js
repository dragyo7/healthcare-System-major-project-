const fs = require('fs');
const path = require('path');

const target = path.resolve(__dirname, '../frontend/src/constants/translations.js');
let content = fs.readFileSync(target, 'utf8');

// Replace the premature closing brace in gu:
content = content.replace(
  '    "Clinical Decision Notice": "સીડીએસ નોટિસ: ક્લિનિકલ માર્ગદર્શિકા પર આધારિત. અંતિમ તબીબી નિર્ણય સારવાર કરતા ચિકિત્સકનો જ રહેશે."\r\n  },',
  '    "Clinical Decision Notice": "સીડીએસ નોટિસ: ક્લિનિકલ માર્ગદર્શિકા પર આધારિત. અંતિમ તબીબી નિર્ણય સારવાર કરતા ચિકિત્સકનો જ રહેશે.",'
);

content = content.replace(
  '    "Clinical Decision Notice": "સીડીએસ નોટિસ: ક્લિનિકલ માર્ગદર્શિકા પર આધારિત. અંતિમ તબીબી નિર્ણય સારવાર કરતા ચિકિત્સકનો જ રહેશે."\n  },',
  '    "Clinical Decision Notice": "સીડીએસ નોટિસ: ક્લિનિકલ માર્ગદર્શિકા પર આધારિત. અંતિમ તબીબી નિર્ણય સારવાર કરતા ચિકિત્સકનો જ રહેશે.",'
);

fs.writeFileSync(target, content, 'utf8');
console.log('Fixed translations.js syntax successfully.');

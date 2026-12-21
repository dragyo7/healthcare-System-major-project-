const fs = require('fs');
let c = fs.readFileSync('multilingual_module/tests/test_multilingual.py', 'utf8');
const regex = /assert\s+"112"\s+in\s+text\s+or\s+"911"\s+in\s+text,\s+f"Emergency number missing in \{lang\}"[\r\n\s]+assert\s+"108"\s+in\s+text\s+or\s+"911"\s+in\s+text,\s+f"Emergency number 108 missing in \{lang\}"/;
const replacement = `assert "112" in text, f"Emergency number 112 missing in {lang}"\n            assert "108" in text, f"Emergency number 108 missing in {lang}"\n            assert "911" not in text, f"US emergency number (911) inappropriately present in India-focused {lang} guidance"`;

if (regex.test(c)) {
  c = c.replace(regex, replacement);
  fs.writeFileSync('multilingual_module/tests/test_multilingual.py', c, 'utf8');
  console.log('REPLACED EMERGENCY TEST ASSERTIONS SUCCESSFULLY');
} else {
  console.log('REGEX DID NOT MATCH');
}

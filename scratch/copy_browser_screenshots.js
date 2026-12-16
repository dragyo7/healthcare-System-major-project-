const fs = require('fs');
const path = require('path');

const brainDir = 'C:\\Users\\ABHYUDAYA\\.gemini\\antigravity-ide\\brain\\602a6171-6f35-4d6f-8c4a-7c6efc972d78';
const destDir = path.join(__dirname, '../audit_evidence/browser_verification_oct24');

if (!fs.existsSync(destDir)) {
  fs.mkdirSync(destDir, { recursive: true });
}

// Find all subagent logs
const logsDir = path.join(brainDir, '.system_generated/logs');
const files = fs.readdirSync(logsDir);

console.log('Log files:', files);

// Read transcript.jsonl
const transcriptPath = path.join(logsDir, 'transcript.jsonl');
const lines = fs.readFileSync(transcriptPath, 'utf8').split('\n').filter(Boolean);

// Look for capture_browser_screenshot steps
let copyCount = 0;
lines.forEach(line => {
  try {
    const obj = JSON.parse(line);
    if (obj.tool_calls) {
      obj.tool_calls.forEach(tc => {
        if (tc.name === 'capture_browser_screenshot') {
          console.log('Found screenshot call:', tc.args);
        }
      });
    }
  } catch (e) {}
});

// Also check .tempmediaStorage for media files created today
const tempMediaDir = path.join(brainDir, '.tempmediaStorage');
const mediaFiles = fs.readdirSync(tempMediaDir)
  .map(f => ({ name: f, stat: fs.statSync(path.join(tempMediaDir, f)) }))
  .filter(f => f.stat.mtimeMs > Date.now() - 3600000) // last 1 hour
  .sort((a, b) => a.stat.mtimeMs - b.stat.mtimeMs);

console.log('Recent media files count:', mediaFiles.length);
mediaFiles.forEach((f, idx) => {
  console.log(`[${idx}] ${f.name} - ${new Date(f.stat.mtimeMs).toLocaleTimeString()} - ${f.stat.size} bytes`);
});

const net = require('net');
const path = require('path');
const fs = require('fs');

function checkPort(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    socket.setTimeout(1000);
    socket.on('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.on('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.on('error', () => {
      resolve(false);
    });
    socket.connect(port, host);
  });
}

(async () => {
  console.log("=== PORT STATUS ===");
  for (const port of [3306, 5000, 5001, 5173, 8000]) {
    const open = await checkPort(port);
    console.log(`Port ${port}: ${open ? 'ACTIVE' : 'INACTIVE'}`);
  }

  console.log("\n=== FRONTEND ENV ===");
  const feEnvPath = path.resolve('frontend/.env');
  if (fs.existsSync(feEnvPath)) {
    const lines = fs.readFileSync(feEnvPath, 'utf8').split('\n');
    lines.forEach(l => {
      const trimmed = l.trim();
      if (trimmed && !trimmed.startsWith('#')) {
        const [k, ...v] = trimmed.split('=');
        if (k.includes('KEY') || k.includes('SECRET')) {
          console.log(`${k}=<REDACTED_LENGTH_${v.join('=').length}>`);
        } else {
          console.log(trimmed);
        }
      }
    });
  }

  console.log("\n=== BACKEND ENV ===");
  const beEnvPath = path.resolve('Portal Major P/Bhumi/Doctor portal/backend/.env');
  if (fs.existsSync(beEnvPath)) {
    const lines = fs.readFileSync(beEnvPath, 'utf8').split('\n');
    lines.forEach(l => {
      const trimmed = l.trim();
      if (trimmed && !trimmed.startsWith('#')) {
        const [k, ...v] = trimmed.split('=');
        if (k.includes('KEY') || k.includes('SECRET') || k.includes('PASSWORD')) {
          console.log(`${k}=<REDACTED>`);
        } else {
          console.log(trimmed);
        }
      }
    });
  }
})();

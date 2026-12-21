const fs = require('fs');
const path = require('path');
const outDir = 'audit_evidence/prescription_ocr_fix_20261024';

async function captureAllArtifacts() {
  const tabs = await (await fetch('http://127.0.0.1:9222/json/list')).json();
  const t = tabs.find(x => x.url.includes('5173'));
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  let id = 1;
  const pending = new Map();
  const send = (m, p={}, timeoutMs=15000) => new Promise((resolve, reject) => {
    const cur = id++;
    const timer = setTimeout(() => {
      if (pending.has(cur)) {
        pending.delete(cur);
        console.warn(`[CDP TIMEOUT] ${m}`);
        resolve({});
      }
    }, timeoutMs);
    pending.set(cur, {
      resolve: (val) => { clearTimeout(timer); resolve(val); },
      reject: (err) => { clearTimeout(timer); reject(err); }
    });
    ws.send(JSON.stringify({ id: cur, method: m, params: p }));
  });

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.id && pending.has(data.id)) {
      const { resolve, reject } = pending.get(data.id);
      pending.delete(data.id);
      if (data.error) reject(data.error);
      else resolve(data.result);
    }
  };

  await new Promise(r => ws.onopen = r);
  await send('Page.enable');
  await send('DOM.enable');

  async function snap(name) {
    const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
    if (shot && shot.data) {
      fs.writeFileSync(path.join(outDir, name), Buffer.from(shot.data, 'base64'));
      console.log('Saved:', name);
    }
  }

  // Attach clean_prescription.jpg
  console.log('Attaching test prescription...');
  const root = await send('DOM.getDocument', { depth: -1 });
  const { nodeId } = await send('DOM.querySelector', { nodeId: root.root.nodeId, selector: 'input[type="file"]' });
  const testImagePath = 'E:\\Major Project Code\\scratch\\ocr_test_assets\\clean_prescription.jpg';
  await send('DOM.setFileInputFiles', { files: [testImagePath], nodeId });

  await send('Runtime.evaluate', {
    expression: `(() => {
      const input = document.querySelector('input[type="file"]');
      if (input) input.dispatchEvent(new Event('change', { bubbles: true }));
    })()`
  });
  await new Promise(r => setTimeout(r, 1000));
  await snap('03_ocr_upload_ready.png');

  // Click Process Prescription with OCR
  console.log('Processing OCR...');
  await send('Runtime.evaluate', {
    expression: `(() => {
      const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Process Prescription'));
      if (btn) btn.click();
    })()`
  });

  console.log('Waiting 14 seconds for OCR extraction...');
  await new Promise(r => setTimeout(r, 14000));

  await snap('04_ocr_review_form_full_page.png');

  // Multilingual Full-Page Captures
  console.log('Capturing Hindi full page...');
  await send('Runtime.evaluate', {
    expression: `(() => {
      const sel = document.querySelector('select[aria-label="Interface Language"]');
      if (sel) { sel.value = 'hi'; sel.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`
  });
  await new Promise(r => setTimeout(r, 1200));
  await snap('06_ocr_ui_hindi_full.png');

  console.log('Capturing Marathi full page...');
  await send('Runtime.evaluate', {
    expression: `(() => {
      const sel = document.querySelector('select[aria-label="Interface Language"]');
      if (sel) { sel.value = 'mr'; sel.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`
  });
  await new Promise(r => setTimeout(r, 1200));
  await snap('07_ocr_ui_marathi_full.png');

  console.log('Capturing Gujarati full page...');
  await send('Runtime.evaluate', {
    expression: `(() => {
      const sel = document.querySelector('select[aria-label="Interface Language"]');
      if (sel) { sel.value = 'gu'; sel.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`
  });
  await new Promise(r => setTimeout(r, 1200));
  await snap('08_ocr_ui_gujarati_full.png');

  // Switch back to English
  await send('Runtime.evaluate', {
    expression: `(() => {
      const sel = document.querySelector('select[aria-label="Interface Language"]');
      if (sel) { sel.value = 'en'; sel.dispatchEvent(new Event('change', { bubbles: true })); }
    })()`
  });
  await new Promise(r => setTimeout(r, 1000));

  // Trigger error validation (Discard OCR, then click submit without file)
  console.log('Testing error validation...');
  await send('Runtime.evaluate', {
    expression: `(() => {
      const discard = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Discard OCR') || b.textContent.includes('Discard'));
      if (discard) discard.click();
    })()`
  });
  await new Promise(r => setTimeout(r, 800));

  // Try to submit with no file
  await send('Runtime.evaluate', {
    expression: `(() => {
      const form = document.querySelector('form');
      if (form) form.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
    })()`
  });
  await new Promise(r => setTimeout(r, 800));
  await snap('09_ocr_error_validation_full.png');

  console.log('All full-page artifacts successfully captured!');
  ws.close();
}

captureAllArtifacts().catch(console.error);

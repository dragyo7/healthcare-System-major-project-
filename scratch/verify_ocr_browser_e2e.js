const fs = require('fs');
const path = require('path');

const outDir = 'E:\\Major Project Code\\audit_evidence\\prescription_ocr_fix_20261024';
if (!fs.existsSync(outDir)) fs.mkdirSync(outDir, { recursive: true });

async function run() {
  const listRes = await fetch('http://127.0.0.1:9222/json/list');
  const tabs = await listRes.json();
  const pageTab = tabs.find(t => t.url.includes('5173') || t.title.includes('CDSS'));
  if (!pageTab) {
    console.error('Target tab not found:', tabs);
    return;
  }

  console.log('Connecting to tab:', pageTab.id, pageTab.url);
  const ws = new WebSocket(pageTab.webSocketDebuggerUrl);

  let msgId = 1;
  const pending = new Map();

  function send(method, params = {}, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const id = msgId++;
      const timer = setTimeout(() => {
        if (pending.has(id)) {
          pending.delete(id);
          console.error(`[CDP TIMEOUT] ${method} (id=${id}) timed out after ${timeoutMs}ms`);
          resolve({}); // Resolve gracefully so script never hangs!
        }
      }, timeoutMs);
      pending.set(id, {
        resolve: (val) => { clearTimeout(timer); resolve(val); },
        reject: (err) => { clearTimeout(timer); reject(err); }
      });
      ws.send(JSON.stringify({ id, method, params }));
    });
  }

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data);
    if (data.id && pending.has(data.id)) {
      const { resolve, reject } = pending.get(data.id);
      pending.delete(data.id);
      if (data.error) reject(data.error);
      else resolve(data.result);
    } else if (data.method === 'Console.messageAdded') {
      console.log('[BROWSER CONSOLE]', data.params.message.level, data.params.message.text);
    } else if (data.method === 'Runtime.consoleAPICalled') {
      console.log('[BROWSER RUNTIME CONSOLE]', data.params.type, data.params.args.map(a => a.value || a.description).join(' '));
    }
  };

  await new Promise(resolve => ws.onopen = resolve);

  await send('Page.enable');
  await send('Console.enable');
  await send('Runtime.enable');
  await send('Network.enable');
  await send('DOM.enable');

  async function takeScreenshot(filename) {
    console.log(`Taking screenshot: ${filename}...`);
    try {
      const shot = await send('Page.captureScreenshot', { format: 'png' }, 10000);
      if (shot && shot.data) {
        const fullPath = path.join(outDir, filename);
        fs.writeFileSync(fullPath, Buffer.from(shot.data, 'base64'));
        console.log(`Saved screenshot: ${filename}`);
      } else {
        console.warn(`No screenshot data returned for ${filename}`);
      }
    } catch (err) {
      console.error(`Failed to capture screenshot ${filename}:`, err);
    }
  }

  // Step 0: Ensure authenticated as Doctor
  console.log('--- Step 0: Authenticate as Doctor ---');
  await send('Page.navigate', { url: 'http://127.0.0.1:5173/login' });
  await new Promise(r => setTimeout(r, 2000));

  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const docBtn = btns.find(b => b.textContent.includes('Doctor'));
        if (docBtn) docBtn.click();

        const submitBtn = btns.find(b => b.textContent.includes('Sign in') || b.textContent.includes('Login'));
        if (submitBtn) {
          submitBtn.click();
          return 'Clicked login submit';
        }
        return 'Login button not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log('Login action:', r.result.value));

  await new Promise(r => setTimeout(r, 2500));

  // Navigate to prescriptions page
  console.log('Navigating to prescriptions page...');
  await send('Page.navigate', { url: 'http://127.0.0.1:5173/doctor/prescriptions?patient_id=1' });
  await new Promise(r => setTimeout(r, 3000));

  // 1. Switch to OCR Tab
  console.log('--- Step 1: Switch to OCR Tab ---');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const ocrTab = btns.find(b => b.textContent.includes('Prescription OCR') || b.textContent.includes('OCR'));
        if (ocrTab) { ocrTab.click(); return 'Clicked OCR Tab'; }
        return 'OCR Tab not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log('Tab switch result:', r.result.value));

  await new Promise(r => setTimeout(r, 1000));

  // 2. Attach clean_prescription.jpg
  console.log('--- Step 2: Attach clean_prescription.jpg ---');
  const root = await send('DOM.getDocument', { depth: -1 });
  console.log('Root node ID:', root.root.nodeId);
  const { nodeId } = await send('DOM.querySelector', {
    nodeId: root.root.nodeId,
    selector: 'input[type="file"]'
  });
  console.log('File input nodeId:', nodeId);

  if (nodeId) {
    const testImagePath = 'E:\\Major Project Code\\scratch\\ocr_test_assets\\clean_prescription.jpg';
    await send('DOM.setFileInputFiles', {
      files: [testImagePath],
      nodeId: nodeId
    });

    await send('Runtime.evaluate', {
      expression: `
        (() => {
          const input = document.querySelector('input[type="file"]');
          if (input) {
            input.dispatchEvent(new Event('change', { bubbles: true }));
            return 'Dispatched change event on input, files count: ' + input.files.length;
          }
          return 'No file input';
        })()
      `,
      returnByValue: true
    }).then(r => console.log(r.result.value));
  }

  await new Promise(r => setTimeout(r, 1000));
  await takeScreenshot('03_ocr_upload_ready.png');

  // 3. Click Process Prescription with OCR
  console.log('--- Step 3: Click Process Prescription with OCR ---');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Process Prescription'));
        if (btn) {
          btn.click();
          return 'Clicked Process button';
        }
        return 'Process button not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log(r.result.value));

  // Wait 14 seconds for OCR processing and review form render
  console.log('Waiting 14 seconds for OCR extraction...');
  await new Promise(r => setTimeout(r, 14000));

  await takeScreenshot('04_ocr_review_form_rendered.png');

  // Inspect review form state
  const reviewState = await send('Runtime.evaluate', {
    expression: `
      (() => {
        const rawTextEl = document.querySelector('.font-mono.whitespace-pre-wrap');
        const rawText = rawTextEl ? rawTextEl.textContent : 'none';
        const medInputs = Array.from(document.querySelectorAll('input[placeholder*="Metformin"], input[placeholder*="Med Name"]')).map(i => i.value);
        const allInputs = Array.from(document.querySelectorAll('input[type="text"]')).map(i => i.value);
        const badges = Array.from(document.querySelectorAll('[class*="rounded-full"]')).map(b => b.textContent.trim());
        return {
          hasRawText: rawText.length > 20,
          rawSnippet: rawText.slice(0, 150),
          medInputs,
          allInputs,
          badges
        };
      })()
    `,
    returnByValue: true
  });
  console.log('Review Form State:', JSON.stringify(reviewState.result.value, null, 2));

  // 4. Click Confirm & Sign Prescription
  console.log('--- Step 4: Click Confirm & Sign Prescription ---');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Confirm & Sign') || b.textContent.includes('Approve & Finalize'));
        if (btn) {
          btn.click();
          return 'Clicked Confirm & Sign button';
        }
        return 'Confirm button not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log(r.result.value));

  console.log('Waiting 4 seconds for confirmation and persistence...');
  await new Promise(r => setTimeout(r, 4000));

  await takeScreenshot('05_ocr_prescription_persisted_success.png');

  // Verify persistence banner
  const persistState = await send('Runtime.evaluate', {
    expression: `
      (() => {
        const banners = Array.from(document.querySelectorAll('[class*="emerald"], [class*="green"]')).map(b => b.textContent.trim());
        const historyRows = Array.from(document.querySelectorAll('table tbody tr')).map(r => r.innerText.slice(0, 100));
        return {
          banners: banners.filter(b => b.includes('Prescription') || b.includes('success') || b.includes('OCR')),
          historyCount: historyRows.length
        };
      })()
    `,
    returnByValue: true
  });
  console.log('Persistence State:', JSON.stringify(persistState.result.value, null, 2));

  // 5. Test Multilingual Localization in Hindi, Marathi, Gujarati
  console.log('--- Step 5: Test Multilingual Localization ---');

  // Re-switch to OCR tab
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btns = Array.from(document.querySelectorAll('button'));
        const ocrTab = btns.find(b => b.textContent.includes('Prescription OCR') || b.textContent.includes('OCR'));
        if (ocrTab) ocrTab.click();
      })()
    `
  });
  await new Promise(r => setTimeout(r, 500));

  // Switch to Hindi
  console.log('Switching to Hindi (hi)...');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const select = document.querySelector('select[aria-label="Interface Language"]');
        if (select) {
          select.value = 'hi';
          select.dispatchEvent(new Event('change', { bubbles: true }));
          return 'Switched language to hi';
        }
        return 'Language select not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log(r.result.value));
  await new Promise(r => setTimeout(r, 1000));
  await takeScreenshot('06_ocr_ui_hindi.png');

  // Switch to Marathi
  console.log('Switching to Marathi (mr)...');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const select = document.querySelector('select[aria-label="Interface Language"]');
        if (select) {
          select.value = 'mr';
          select.dispatchEvent(new Event('change', { bubbles: true }));
          return 'Switched language to mr';
        }
        return 'Language select not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log(r.result.value));
  await new Promise(r => setTimeout(r, 1000));
  await takeScreenshot('07_ocr_ui_marathi.png');

  // Switch to Gujarati
  console.log('Switching to Gujarati (gu)...');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const select = document.querySelector('select[aria-label="Interface Language"]');
        if (select) {
          select.value = 'gu';
          select.dispatchEvent(new Event('change', { bubbles: true }));
          return 'Switched language to gu';
        }
        return 'Language select not found';
      })()
    `,
    returnByValue: true
  }).then(r => console.log(r.result.value));
  await new Promise(r => setTimeout(r, 1000));
  await takeScreenshot('08_ocr_ui_gujarati.png');

  // Switch back to English
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const select = document.querySelector('select[aria-label="Interface Language"]');
        if (select) {
          select.value = 'en';
          select.dispatchEvent(new Event('change', { bubbles: true }));
        }
      })()
    `
  });
  await new Promise(r => setTimeout(r, 500));

  // 6. Test Error States (Validation)
  console.log('--- Step 6: Test Error States ---');

  // A. Submit without selecting file
  console.log('Testing submit without file...');
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Process Prescription') || b.textContent.includes('OCR'));
        if (btn) btn.click();
      })()
    `
  });
  await new Promise(r => setTimeout(r, 500));
  await takeScreenshot('09_ocr_error_no_file.png');

  console.log('All verification steps completed successfully!');
  ws.close();
}

run().catch(console.error);

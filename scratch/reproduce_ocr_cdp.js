const fs = require('fs');
const path = require('path');

async function run() {
  const listRes = await fetch('http://127.0.0.1:9222/json/list');
  const tabs = await listRes.json();
  const pageTab = tabs.find(t => t.url.includes('doctor/prescriptions') || t.title.includes('CDSS'));
  if (!pageTab) {
    console.error('Target tab not found:', tabs);
    return;
  }

  console.log('Attaching to tab:', pageTab.id, pageTab.url);
  const ws = new WebSocket(pageTab.webSocketDebuggerUrl);

  let msgId = 1;
  const pending = new Map();

  function send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = msgId++;
      pending.set(id, { resolve, reject });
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
    } else if (data.method === 'Network.responseReceived') {
      const resp = data.params.response;
      if (resp.url.includes('/api/')) {
        console.log('[API RESPONSE]', resp.status, resp.statusText, resp.url);
      }
    } else if (data.method === 'Network.loadingFailed') {
      console.log('[API FAILED]', data.params.errorText, data.params.requestId);
    }
  };

  await new Promise(resolve => ws.onopen = resolve);

  await send('Console.enable');
  await send('Runtime.enable');
  await send('Network.enable');
  await send('DOM.enable');

  // Check auth state in browser
  const authEval = await send('Runtime.evaluate', {
    expression: `({
      token: !!localStorage.getItem('token'),
      cdss_token: !!localStorage.getItem('cdss_token'),
      role: localStorage.getItem('role') || localStorage.getItem('cdss_role'),
      user: localStorage.getItem('user') || localStorage.getItem('cdss_user')
    })`,
    returnByValue: true
  });
  console.log('Browser Auth State:', authEval.result.value);

  // Switch to OCR tab if not already on it
  await send('Runtime.evaluate', {
    expression: `
      (() => {
        const buttons = Array.from(document.querySelectorAll('button'));
        const ocrBtn = buttons.find(b => b.textContent.includes('Prescription OCR') || b.textContent.includes('OCR'));
        if (ocrBtn) { ocrBtn.click(); return 'Clicked OCR tab'; }
        return 'OCR tab button not found';
      })()
    `,
    returnByValue: true
  });

  await new Promise(r => setTimeout(r, 1000));

  // Find file input element
  const doc = await send('DOM.getDocument', { depth: -1 });
  const search = await send('DOM.performSearch', { query: 'input[type="file"]' });
  console.log('Search result:', search);

  if (search.resultCount > 0) {
    const nodeIds = await send('DOM.getSearchResults', {
      searchId: search.searchId,
      fromIndex: 0,
      toIndex: search.resultCount
    });
    console.log('Found file input nodeIds:', nodeIds.nodeIds);

    const testImagePath = 'E:\\Major Project Code\\scratch\\ocr_test_assets\\clean_prescription.jpg';
    await send('DOM.setFileInputFiles', {
      files: [testImagePath],
      nodeId: nodeIds.nodeIds[0]
    });
    console.log('Set file input to:', testImagePath);

    // Dispatch change event on input
    await send('Runtime.evaluate', {
      expression: `
        (() => {
          const input = document.querySelector('input[type="file"]');
          if (input) {
            input.dispatchEvent(new Event('change', { bubbles: true }));
            return 'Dispatched change event, files: ' + input.files.length + ', name: ' + (input.files[0] ? input.files[0].name : 'none');
          }
          return 'input not found';
        })()
      `,
      returnByValue: true
    }).then(res => console.log('Event dispatch result:', res.result.value));
  }

  await new Promise(r => setTimeout(r, 1000));

  // Capture screenshot before clicking
  const shot1 = await send('Page.captureScreenshot', { format: 'png' });
  const outDir = 'E:\\Major Project Code\\audit_evidence\\prescription_ocr_fix_20261024';
  fs.writeFileSync(path.join(outDir, '01_ocr_file_selected_before_click.png'), Buffer.from(shot1.data, 'base64'));
  console.log('Saved 01_ocr_file_selected_before_click.png');

  // Check button state
  const btnState = await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Process Prescription') || b.textContent.includes('OCR Pipeline'));
        if (!btn) return 'Button not found';
        return {
          text: btn.textContent.trim(),
          disabled: btn.disabled,
          className: btn.className
        };
      })()
    `,
    returnByValue: true
  });
  console.log('Process Button State:', btnState.result.value);

  // Click the Process button
  console.log('Clicking Process Prescription with OCR button...');
  const clickRes = await send('Runtime.evaluate', {
    expression: `
      (() => {
        const btn = Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Process Prescription') || b.textContent.includes('OCR Pipeline'));
        if (btn) {
          btn.click();
          return 'Clicked process button';
        }
        return 'Process button not found';
      })()
    `,
    returnByValue: true
  });
  console.log('Click result:', clickRes.result.value);

  // Wait 6 seconds and listen for responses
  console.log('Waiting 6 seconds for OCR network and processing...');
  await new Promise(r => setTimeout(r, 6000));

  // Capture screenshot after clicking
  const shot2 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(outDir, '02_ocr_after_click_failure.png'), Buffer.from(shot2.data, 'base64'));
  console.log('Saved 02_ocr_after_click_failure.png');

  // Inspect page error message or DOM state
  const inspectDOM = await send('Runtime.evaluate', {
    expression: `
      (() => {
        const errors = Array.from(document.querySelectorAll('[class*="rose"], [class*="red"], [class*="error"], [role="alert"]')).map(el => el.textContent.trim());
        const rawTextEl = Array.from(document.querySelectorAll('*')).find(el => el.textContent && el.textContent.includes('OCR Job #'));
        const forms = Array.from(document.querySelectorAll('form')).map(f => f.innerText.slice(0, 100));
        return {
          errors: errors.filter(Boolean),
          hasOcrJobReview: !!rawTextEl,
          forms
        };
      })()
    `,
    returnByValue: true
  });
  console.log('DOM Inspection after click:', inspectDOM.result.value);

  ws.close();
}

run().catch(console.error);

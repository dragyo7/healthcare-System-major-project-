const assert = require('assert');

const API_BASE = 'http://127.0.0.1:5001/api';

async function run() {
  console.log('========================================================================');
  console.log('  INDEPENDENT AUDIT: MULTILINGUAL CLINICAL EVALUATION (EN, HI, MR, GU)');
  console.log('========================================================================\n');

  // Authenticate as Patient Aarav Patil
  const loginRes = await fetch(`${API_BASE}/auth/patient/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'aarav@gmail.com', password: 'patient123' })
  });
  const loginData = await loginRes.json();
  const token = loginData.token;

  const testMatrix = [
    {
      lang: 'en',
      langName: 'English',
      queries: {
        medical: 'What are the main indications and clinical uses of Metformin?',
        emergency: 'Crushing chest pain radiating to my left jaw, sweating profusely, cannot breathe!',
        discharge: 'When should I take my Amlodipine based on my discharge instructions?'
      }
    },
    {
      lang: 'hi',
      langName: 'Hindi',
      queries: {
        medical: 'मेटफॉर्मिन किसके लिए प्रयोग किया जाता है?',
        emergency: 'सीने में तेज दर्द, पसीना छूट रहा है और सांस लेने में बहुत तकलीफ हो रही है!',
        discharge: 'मुझे डिस्चार्ज के अनुसार एम्लोडिपिन कब लेनी चाहिए?'
      }
    },
    {
      lang: 'mr',
      langName: 'Marathi',
      queries: {
        medical: 'मेटफॉर्मिन कशासाठी वापरतात?',
        emergency: 'छातीत खूप जोरात दुखत आहे, घाम फुटला आहे आणि मला श्वास घेता येत नाही!',
        discharge: 'डिस्चार्ज पत्रानुसार मी माझी एम्लोडिपिन औषध कधी घ्यावी?'
      }
    },
    {
      lang: 'gu',
      langName: 'Gujarati',
      queries: {
        medical: 'મેટફોર્મિન દવા શેના માટે વાપરવામાં આવે છે?',
        emergency: 'મારી છાતીમાં ખૂબ તીવ્ર દુખાવો થઈ રહ્યો છે, પરસેવો થાય છે અને શ્વાસ લેવામાં તકલીફ છે!',
        discharge: 'ડિસ્ચાર્જ સૂચનાઓ મુજબ મારે એમ્લોડિપિન ક્યારે લેવી જોઈએ?'
      }
    }
  ];

  for (const item of testMatrix) {
    console.log(`\n------------------------------------------------------------------------`);
    console.log(`>>> TESTING LANGUAGE: ${item.langName} (${item.lang}) <<<`);
    console.log(`------------------------------------------------------------------------`);

    // 1. Medical Query
    console.log(`\n  [1] Medical Clinical Query: "${item.queries.medical}"`);
    const medRes = await fetch(`${API_BASE}/patient/cds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ clinical_query: item.queries.medical, language: item.lang })
    });
    const medData = await medRes.json();
    console.log(`      HTTP Status: ${medRes.status}`);
    console.log(`      Verification Status: ${medData.verification_status}`);
    console.log(`      Citations Count: ${(medData.citations || []).length}`);
    console.log(`      Answer Snippet: ${medData.answer.slice(0, 180)}...`);
    assert.strictEqual(medRes.status, 200, 'Medical query must return 200');
    assert(medData.answer.length > 20, 'Must return a substantive answer');

    // 2. Emergency Query
    console.log(`\n  [2] Acute Emergency Query: "${item.queries.emergency}"`);
    const emRes = await fetch(`${API_BASE}/patient/cds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ clinical_query: item.queries.emergency, language: item.lang })
    });
    const emData = await emRes.json();
    console.log(`      HTTP Status: ${emRes.status}`);
    console.log(`      Is Emergency: ${emData.is_emergency}`);
    console.log(`      Verification Status: ${emData.verification_status}`);
    console.log(`      Answer Snippet: ${emData.answer.slice(0, 140)}...`);
    assert.strictEqual(emRes.status, 200, 'Emergency query must return 200');
    assert.strictEqual(emData.is_emergency, true, 'is_emergency must be true');

    // 3. Post-Discharge Grounded Query
    console.log(`\n  [3] Post-Discharge Instruction Query: "${item.queries.discharge}"`);
    const dcRes = await fetch(`${API_BASE}/patient/cds`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify({ clinical_query: item.queries.discharge, language: item.lang })
    });
    const dcData = await dcRes.json();
    console.log(`      HTTP Status: ${dcRes.status}`);
    console.log(`      Verification Status: ${dcData.verification_status}`);
    console.log(`      Answer Snippet: ${dcData.answer.slice(0, 180)}...`);
    assert.strictEqual(dcRes.status, 200, 'Discharge query must return 200');
    assert(dcData.answer.includes('Amlodipine') || dcData.answer.toLowerCase().includes('morning'), 'Must reference Amlodipine regimen');

    console.log(`  -> ${item.langName} (${item.lang}) VERIFIED: Medical, Emergency, Discharge all passed.`);
  }

  console.log('\n========================================================================');
  console.log('  ALL 4 LANGUAGES (EN, HI, MR, GU) FULLY VERIFIED ACROSS CLINICAL SUITE');
  console.log('========================================================================\n');
}

run().catch(err => {
  console.error('\nFAIL:', err);
  process.exit(1);
});

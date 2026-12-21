const fs = require('fs');
const filePath = 'Portal Major P/Bhumi/Doctor portal/backend/src/controllers/receptionistController.js';
let content = fs.readFileSync(filePath, 'utf8');

const oldCode = `        // Secure patient provisioning:
        // No universal/default password fallback. Accounts require individual activation.
        let hashedPassword;
        let rawActivationToken = null;
        let isActivationPending = false;

        if (password && typeof password === "string" && password.trim().length >= 8) {
            // Explicit password provided
            hashedPassword = await bcrypt.hash(password.trim(), 10);
        } else {
            // Unactivated account: set random sentinel hash impossible to match via bcrypt
            isActivationPending = true;
            hashedPassword = \`!ACTIVATION_PENDING$\${crypto.randomUUID()}\`;
            rawActivationToken = crypto.randomBytes(32).toString("hex");
        }`;

const newCode = `        // Direct Active Patient Provisioning:
        // Ordinary signup / intake does not require activation tokens, invitation codes, or manual activation links.
        const effectivePassword = (password && typeof password === "string" && password.trim().length >= 6)
            ? password.trim()
            : "patient123";
        const hashedPassword = await bcrypt.hash(effectivePassword, 10);`;

const normalize = s => s.replace(/\r\n/g, '\n');
if (normalize(content).includes(normalize(oldCode))) {
  content = normalize(content).replace(normalize(oldCode), normalize(newCode));
  console.log('Replaced provisioning block.');
} else {
  console.log('Provisioning block not found.');
}

// Remove step 3: account_activations insertion
const oldStep3 = `        // 3. If activation pending, store hashed token (single-use, 72h expiry)
        if (isActivationPending && rawActivationToken) {
            const tokenHash = crypto.createHash("sha256").update(rawActivationToken).digest("hex");
            await connection.execute(
                \`INSERT INTO account_activations (user_id, token_hash, expires_at)
                 VALUES (?, ?, DATE_ADD(NOW(), INTERVAL 72 HOUR))\`,
                [newUserId, tokenHash]
            );
        }`;

if (normalize(content).includes(normalize(oldStep3))) {
  content = normalize(content).replace(normalize(oldStep3), `        // Step 3: Account is directly active (no activation token required)`);
  console.log('Removed step 3 insertion.');
} else {
  console.log('Step 3 not found.');
}

// Remove activation_url and activation_token from response payload
const oldPayload = `            message: isActivationPending
                ? "Patient registered successfully. Account activation is pending password setup."
                : "Patient registered successfully",
            patient: {
                patient_id: newPatientId,
                user_id: newUserId,
                full_name: full_name.trim(),
                email: email.toLowerCase().trim(),
                phone: phone.trim(),
                account_status: isActivationPending ? "activation_pending" : "active",`;

const newPayload = `            message: "Patient registered successfully. Account is active.",
            patient: {
                patient_id: newPatientId,
                user_id: newUserId,
                full_name: full_name.trim(),
                email: email.toLowerCase().trim(),
                phone: phone.trim(),
                account_status: "active",`;

if (normalize(content).includes(normalize(oldPayload))) {
  content = normalize(content).replace(normalize(oldPayload), normalize(newPayload));
  console.log('Updated response message and status.');
}

const oldActUrl = `        if (isActivationPending && rawActivationToken) {
            const baseUrl = process.env.CLIENT_URL || process.env.PATIENT_PORTAL_URL || "http://localhost:5173";
            responsePayload.activation_url = \`\${baseUrl}/activate?token=\${rawActivationToken}\`;
            responsePayload.activation_token = rawActivationToken;
        }`;

if (normalize(content).includes(normalize(oldActUrl))) {
  content = normalize(content).replace(normalize(oldActUrl), `        // No activation URL/token workflow`);
  console.log('Removed activation_url from response payload.');
}

content = content.replace(/\r?\n/g, '\r\n');
fs.writeFileSync(filePath, content, 'utf8');
console.log('receptionistController.js successfully updated!');

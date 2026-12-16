with open('Portal Major P/Bhumi/Doctor portal/backend/src/controllers/receptionistController.js', 'r', encoding='utf-8') as f:
    content = f.read()

target = """        await connection.beginTransaction();

        let hashedPassword;
        let rawActivationToken = null;
        let isActivationPending = false;

        if (password && typeof password === "string" && password.trim().length >= 8) {
            hashedPassword = await bcrypt.hash(password.trim(), 10);
        } else {
            isActivationPending = true;
            hashedPassword = `!ACTIVATION_PENDING$${crypto.randomUUID()}`;
            rawActivationToken = crypto.randomBytes(32).toString("hex");
        }

        // 1. Insert user
        const [userResult] = await connection.execute(
            `INSERT INTO users (full_name, email, password, role, phone)
             VALUES (?, ?, ?, 'doctor', ?)`,
            [
                full_name.trim(),
                email.toLowerCase().trim(),
                hashedPassword,
                phone.trim()
            ]
        );

        const newUserId = userResult.insertId;

        // 2. Insert doctor profile
        const [docResult] = await connection.execute(
            `INSERT INTO doctors (user_id, specialization, qualification, license_number, experience_years, bio)
             VALUES (?, ?, ?, ?, ?, ?)`,
            [
                newUserId,
                specialization.trim(),
                qualification ? qualification.trim() : "MBBS",
                license_number ? license_number.trim() : null,
                experience_years ? parseInt(experience_years, 10) || 0 : 0,
                bio ? bio.trim() : null
            ]
        );

        const newDoctorId = docResult.insertId;

        // 3. If activation pending, store hashed token (single-use, 72h expiry)
        if (isActivationPending && rawActivationToken) {
            const tokenHash = crypto.createHash("sha256").update(rawActivationToken).digest("hex");
            await connection.execute(
                `INSERT INTO account_activations (user_id, token_hash, expires_at)
                 VALUES (?, ?, DATE_ADD(NOW(), INTERVAL 72 HOUR))`,
                [newUserId, tokenHash]
            );
        }

        await connection.commit();

        const baseUrl = req.headers.origin || "http://localhost:5173";
        const responsePayload = {
            message: isActivationPending
                ? "Physician registered successfully. Account activation is pending password setup."
                : "Physician registered successfully with active credentials.",
            doctor: {
                doctor_id: newDoctorId,
                user_id: newUserId,
                full_name: full_name.trim(),
                email: email.toLowerCase().trim(),
                phone: phone.trim(),
                specialization: specialization.trim(),
                qualification: qualification ? qualification.trim() : "MBBS",
                license_number: license_number ? license_number.trim() : null,
                account_status: isActivationPending ? "activation_pending" : "active"
            }
        };

        if (isActivationPending && rawActivationToken) {
            responsePayload.activation_url = `${baseUrl}/activate?token=${rawActivationToken}`;
            responsePayload.activation_token = rawActivationToken;
        }

        return res.status(201).json(responsePayload);"""

replacement = """        // Direct Active Physician Provisioning with Mandatory Secure Unique Password:
        // Ordinary signup / intake does not require activation tokens, invitation codes, or manual activation links.
        if (!password || typeof password !== "string" || password.trim().length < 8) {
            return res.status(400).json({
                message: "A secure physician account password (at least 8 characters) is required.",
                field: "password"
            });
        }

        await connection.beginTransaction();

        const hashedPassword = await bcrypt.hash(password.trim(), 10);

        // 1. Insert user
        const [userResult] = await connection.execute(
            `INSERT INTO users (full_name, email, password, role, phone)
             VALUES (?, ?, ?, 'doctor', ?)`,
            [
                full_name.trim(),
                email.toLowerCase().trim(),
                hashedPassword,
                phone.trim()
            ]
        );

        const newUserId = userResult.insertId;

        // 2. Insert doctor profile
        const [docResult] = await connection.execute(
            `INSERT INTO doctors (user_id, specialization, qualification, license_number, experience_years, bio)
             VALUES (?, ?, ?, ?, ?, ?)`,
            [
                newUserId,
                specialization.trim(),
                qualification ? qualification.trim() : "MBBS",
                license_number ? license_number.trim() : null,
                experience_years ? parseInt(experience_years, 10) || 0 : 0,
                bio ? bio.trim() : null
            ]
        );

        const newDoctorId = docResult.insertId;

        await connection.commit();

        const responsePayload = {
            message: "Physician registered successfully with active credentials.",
            doctor: {
                doctor_id: newDoctorId,
                user_id: newUserId,
                full_name: full_name.trim(),
                email: email.toLowerCase().trim(),
                phone: phone.trim(),
                specialization: specialization.trim(),
                qualification: qualification ? qualification.trim() : "MBBS",
                license_number: license_number ? license_number.trim() : null,
                account_status: "active"
            }
        };

        return res.status(201).json(responsePayload);"""

if target in content:
    content = content.replace(target, replacement)
    with open('Portal Major P/Bhumi/Doctor portal/backend/src/controllers/receptionistController.js', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully updated registerDoctor in receptionistController.js")
else:
    print("Target block for registerDoctor not found")

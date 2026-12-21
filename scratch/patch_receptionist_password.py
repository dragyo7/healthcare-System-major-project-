with open('Portal Major P/Bhumi/Doctor portal/backend/src/controllers/receptionistController.js', 'r', encoding='utf-8') as f:
    content = f.read()

target = """        // Direct Active Patient Provisioning:
        // Ordinary signup / intake does not require activation tokens, invitation codes, or manual activation links.
        const effectivePassword = (password && typeof password === "string" && password.trim().length >= 6)
            ? password.trim()
            : "patient123";
        const hashedPassword = await bcrypt.hash(effectivePassword, 10);"""

replacement = """        // Direct Active Patient Provisioning with Mandatory Secure Unique Password:
        // Ordinary signup / intake does not require activation tokens, invitation codes, or manual activation links.
        // Predictable shared passwords (e.g. 'patient123') are strictly forbidden.
        if (!password || typeof password !== "string" || password.trim().length < 8) {
            return res.status(400).json({
                message: "A secure patient-chosen password (at least 8 characters) is required for registration.",
                field: "password"
            });
        }
        const hashedPassword = await bcrypt.hash(password.trim(), 10);"""

if target in content:
    content = content.replace(target, replacement)
    with open('Portal Major P/Bhumi/Doctor portal/backend/src/controllers/receptionistController.js', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Successfully updated receptionistController.js")
else:
    print("Target block not found")
